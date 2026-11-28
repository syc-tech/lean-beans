"""Project-local Beans peer. Python 3.9+ and OpenSSH 8.2+."""
import argparse
import base64
import contextvars
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

if __name__ == "__main__":
    sys.modules["beans"] = sys.modules[__name__]
import bean_events

def state_dir(project):
    """Keep existing identities in place when opening an older workspace."""
    legacy = project / ".beans"
    if (legacy / "store.sqlite3").is_file():
        return legacy
    return project / ".leanbeans"


ROOT = Path.cwd().resolve()
STATE = state_dir(ROOT)
MAX_OBJECT = 16 * 1024 * 1024
MAX_MANIFEST = 1024 * 1024
NAMESPACE = "lean-beans.inventory.v1"
CAPS = ["serve-objects", "signed-inventory", "signed-releases", "mesh-lookup", "proof-bounties-v1", "forward-bounty-search", "group-replication", "markdown-notes","events-v1","mailbox-v1"]
PEER_ERRORS = (ValueError, OSError, KeyError, TypeError, AttributeError, HTTPException, subprocess.SubprocessError)
DIGEST = re.compile(r"[0-9a-f]{64}")

RELAY_CAPS = ["serve-objects", "signed-inventory", "mesh-lookup", "mesh-relay-v1","events-v1","mailbox-v1"]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pack(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity_id(pub):
    return digest(pub.encode())


def run_key(*args, data=b""):
    result = subprocess.run(["ssh-keygen", *map(str, args)], input=data,
                            capture_output=True, timeout=15)
    require(result.returncode == 0, "OpenSSH key operation failed")
    return result.stdout


def public_key(path):
    fields = run_key("-y", "-P", "", "-f", path).decode().split()
    require(fields[0] == "ssh-ed25519", "expected an Ed25519 key")
    return " ".join(fields[:2])


@contextlib.contextmanager
def key_file(secret=None):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "identity"
        if secret is not None:
            path.write_text(secret)
            path.chmod(0o600)
        yield path


_transaction = contextvars.ContextVar("beans_transaction", default=None)


@contextlib.contextmanager
def transaction():
    with database(True) as db:
        token = _transaction.set(db)
        try:
            yield db
        finally:
            _transaction.reset(token)


@contextlib.contextmanager
def database(write=False):
    if _transaction.get() is not None:
        yield _transaction.get()
        return
    db = sqlite3.connect(STATE / "store.sqlite3", timeout=15)
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
    finally:
        db.close()


def validate_name(name):
    require(isinstance(name, str) and 0 < len(name) <= 80 and name.isprintable(),
            "use a printable identity name of 1–80 characters")


BOOTSTRAP_ID = "229662a1fe33a6a23bb07f50fa471fefa97f8918bb42b50bdb40621ec81df310"
BOOTSTRAP_URL = "http://bootstrap.leanbeans.dev:7331"


def default_peer(db, owner):
    if owner != BOOTSTRAP_ID and os.environ.get("BEANS_NO_DEFAULT_PEER") != "1":
        db.execute("INSERT INTO seeds VALUES(?,?,?)",(owner,BOOTSTRAP_ID,BOOTSTRAP_URL))


def create(db, name):
    validate_name(name)
    with key_file() as path:
        run_key("-q", "-t", "ed25519", "-N", "", "-C", "", "-f", path)
        pub = public_key(path)
        add_user(db, name, pub, path.read_text())
        default_peer(db,identity_id(pub))


def add_user(db, name, pub, secret):
    uid = identity_id(pub)
    db.execute("INSERT INTO users VALUES(?,?,?,?)", (uid, name, pub, secret))


def resolve_identity(db, name):
    if name is None:
        row = db.execute("SELECT * FROM users ORDER BY rowid LIMIT 1").fetchone()
    else:
        row = db.execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
    require(row is not None, "unknown identity")
    return row


def initialize(create_default):
    os.umask(0o077)
    require(not STATE.is_symlink(), f"{STATE.name} must be a local directory")
    STATE.mkdir(mode=0o700, exist_ok=True)
    STATE.chmod(0o700)
    # Protect generated keys and caches even in a consuming project's Git repository.
    try:
        with (STATE / ".gitignore").open("x") as ignore:
            ignore.write("*\n")
    except FileExistsError:
        pass
    with database(True) as db:
        for ddl in (*bean_events.DDL,
            "users(id TEXT PRIMARY KEY,name TEXT UNIQUE,pub TEXT,secret TEXT)",
            "seeds(owner TEXT,id TEXT,url TEXT,PRIMARY KEY(owner,id))",
            "files(owner TEXT,path TEXT,hash TEXT,PRIMARY KEY(owner,path))",
            "history_settings(owner TEXT,gid TEXT,PRIMARY KEY(owner,gid))",
            "history_cache(owner TEXT,gid TEXT,id TEXT,generation INTEGER,data BLOB,PRIMARY KEY(owner,gid,id))",
            "drafts(id INTEGER PRIMARY KEY AUTOINCREMENT,owner TEXT,op TEXT,args TEXT,UNIQUE(owner,op,args))",
            "replicas(owner TEXT,gid TEXT,state TEXT,PRIMARY KEY(owner,gid))",
            "proof_private(owner TEXT,kind TEXT,id TEXT,data TEXT,PRIMARY KEY(owner,kind,id))",
            "objects(hash TEXT PRIMARY KEY,data BLOB)",
        ):
            db.execute("CREATE TABLE IF NOT EXISTS " + ddl)
        db.execute("CREATE TABLE IF NOT EXISTS peer_migrations(version INTEGER PRIMARY KEY)")
        if db.execute("INSERT OR IGNORE INTO peer_migrations VALUES(1)").rowcount:
            for row in db.execute("SELECT id FROM users WHERE NOT EXISTS (SELECT 1 FROM seeds WHERE owner=users.id)"):
                default_peer(db,row["id"])
        if create_default and not db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            create(db, "default")


def file_name(value):
    require(isinstance(value, str) and value.isprintable() and len(value) <= 1024
            and "\\" not in value and all(
                part and not part.startswith(".") for part in value.split("/")),
            "use a relative project path without hidden or parent components")
    return value


def seed_values(uid, url):
    require(isinstance(uid, str) and DIGEST.fullmatch(uid), "invalid identity ID")
    require(isinstance(url,str) and len(url)<=2048 and url.isascii() and
            all(32 < ord(ch) < 127 for ch in url) and "\\" not in url, "invalid peer URL")
    parts = urlsplit(url)
    require(parts.scheme in ("http", "https") and parts.hostname and parts.username is None
            and (parts.port is None or parts.port > 0)
            and parts.path in ("", "/") and not parts.query and not parts.fragment,
            "expected a peer origin such as http://localhost:7331")
    return uid, url.rstrip("/")


def files(db, uid):
    rows = db.execute("SELECT path,hash FROM files WHERE owner=? ORDER BY path", (uid,))
    return {r["path"]: r["hash"] for r in rows}


def seeds(db, uid):
    return dict(db.execute("SELECT id,url FROM seeds WHERE owner=? ORDER BY id", (uid,)))


def store(db, uid, path, data):
    h = digest(data)
    db.execute("INSERT OR IGNORE INTO objects VALUES(?,?)", (h, data))
    db.execute("INSERT OR REPLACE INTO files VALUES(?,?,?)", (uid, path, h))
    return h


def checked_files(mapping):
    require(isinstance(mapping, dict), "invalid file index")
    for path, h in mapping.items():
        file_name(path)
        require(isinstance(h, str) and DIGEST.fullmatch(h), "invalid object hash")
    return mapping


def manifest(db, user, capabilities=CAPS):
    body = {"version": 1, "key": user["pub"], "name": user["name"],
            "capabilities": capabilities, "files": files(db, user["id"])}
    envelope = signed(user, NAMESPACE, body)
    return pack({"inventory": body, "signature": envelope["signature"]})


def verify_manifest(envelope, uid):
    body = envelope["inventory"]
    verify_signature(body, envelope["signature"], uid, NAMESPACE)
    require(body["version"] == 1, "invalid inventory version")
    return checked_files(body["files"])


def verify_signature(body, signature, uid, namespace):
    pub = body["key"]
    require(identity_id(pub) == uid, "unexpected peer identity")
    require(re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/]+=*", pub), "invalid peer key")
    with tempfile.TemporaryDirectory() as directory:
        signers = Path(directory) / "signers"
        sig = Path(directory) / "signature"
        signers.write_text("peer " + pub + "\n")
        sig.write_text(signature)
        run_key("-Y", "verify", "-I", "peer", "-f", signers, "-s", sig,
                "-n", namespace, data=pack(body))


# Releases live in the same content store as published files, so ordinary
# replication and identity backups preserve the publisher's original signature.
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*")
RELEASE_NS = "lean-beans.release.v1"
MESH_NS = "lean-beans.mesh.v1"
FANOUT = 8
MAX_VISITS = 64


def token(value):
    require(isinstance(value, str) and len(value) <= 100 and TOKEN.fullmatch(value),
            "invalid package, alias, or release name")
    return value


def signed(user, namespace, body):
    with key_file(user["secret"]) as path:
        sig = run_key("-Y", "sign", "-n", namespace, "-f", path, data=pack(body))
    return {"body": body, "signature": sig.decode()}


def git(*args, cwd=None, env=None):
    result = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True)
    require(result.returncode == 0, result.stderr.decode(errors="replace").strip() or "git failed")
    return result.stdout.decode().strip()


def package_key(uid, package):
    return digest(pack([uid, token(package)]))


def publish_release(db, user, package, tag):
    token(tag)
    git("check-ref-format", "refs/tags/" + tag)
    key = package_key(user["id"], package)
    prefix = f"releases/{key}/{tag}/"
    require(not db.execute("SELECT 1 FROM files WHERE owner=? AND path=?",
                           (user["id"], prefix + "record")).fetchone(), "release already exists")
    commit = git("rev-parse", "--verify", "HEAD^{commit}")
    require(re.fullmatch(r"[0-9a-f]{40}", commit), "release requires a SHA-1 Git repository")
    with tempfile.TemporaryDirectory() as tmp:
        git("init", "--bare", "-q", tmp)
        git("fetch", "-q", "--no-tags", str(ROOT), commit, cwd=tmp)
        git("update-ref", "refs/heads/release", commit, cwd=tmp)
        bundle = Path(tmp) / "release.bundle"
        git("bundle", "create", str(bundle), "refs/heads/release", cwd=tmp)
        require(bundle.stat().st_size <= MAX_OBJECT, "release bundle exceeds 16 MiB")
        h = store(db, user["id"], prefix + "bundle", bundle.read_bytes())
    body = {"key": user["pub"], "package": package, "tag": tag, "commit": commit, "bundle": h}
    record = signed(user, RELEASE_NS, body)
    store(db, user["id"], prefix + "record", pack(record))
    print(f"beans://{user['id']}/{package} {tag} {commit}")


def release_index(db, owner):
    result = {}
    rows = db.execute("SELECT path,hash FROM files WHERE owner=? AND path LIKE '%/record'", (owner,))
    for path, h in rows:
        parts = path.split("/")
        if len(parts) == 6 and parts[0] == "seeds":
            parts = parts[2:]
        if len(parts) == 4 and parts[0] == "releases" and DIGEST.fullmatch(parts[1]):
            result.setdefault(parts[1], []).append(h)
    return result


def closest(peers, key, limit=FANOUT):
    return sorted(peers, key=lambda uid: int(uid, 16) ^ int(key, 16))[:limit]


def mesh_lookup(db, user, target, mesh):
    with mesh.lock:
        leases = {uid: item for uid, item in mesh.leases.items()
                  if item["expires"] > time.time()}
    contacts = {uid: item["url"] for uid, item in leases.items()}
    contacts.update(seeds(db, user["id"]))
    providers = {uid: lease["url"] for uid, lease in leases.items() if target in lease["packages"]}
    body = {"key": user["pub"], "target": target,
            "closer": {uid: contacts[uid] for uid in closest(contacts, target)},
            "providers": {uid: providers[uid] for uid in closest(providers, target)},
            "records": release_index(db, user["id"]).get(target, [])}
    return signed(user, MESH_NS, body)


class Mesh:
    def __init__(self):
        self.leases = {}
        self.lock = threading.Lock()

    def receive(self, envelope):
        body = envelope["body"]
        uid = identity_id(body["key"])
        seed_values(uid, body["url"])
        require(isinstance(body["expires"], int) and time.time() < body["expires"] <= time.time() + 300,
                "invalid announcement expiry")
        keys = body["packages"]
        require(isinstance(keys, list) and len(keys) <= 1024 and all(
            isinstance(k, str) and DIGEST.fullmatch(k) for k in keys), "invalid package keys")
        verify_signature(body, envelope["signature"], uid, MESH_NS)
        with self.lock:
            self.leases = {k: v for k, v in self.leases.items() if v["expires"] > time.time()}
            require(uid in self.leases or len(self.leases) < 1024, "routing table full")
            if body["expires"] >= self.leases.get(uid, {}).get("expires", 0):
                self.leases[uid] = body

    def announce(self, uid, url, stop):
        while not stop.is_set():
            try:
                with database() as db:
                    user = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                    keys = sorted(release_index(db, uid))
                    peers = seeds(db, uid)
                lease = signed(user, MESH_NS, {"key": user["pub"], "url": url,
                               "expires": int(time.time()) + 180, "packages": keys})
                self.receive(lease)
                with self.lock:
                    known = {k: v["url"] for k, v in self.leases.items() if v["expires"] > time.time()}
                known.update(peers)
                known.pop(uid, None)
                destinations = set(peers)
                for target in [uid] + keys:
                    destinations.update(closest(known, target))
                for peer in destinations - {uid}:
                    if stop.is_set():
                        return
                    try:
                        bean_events.call(known[peer],"mesh.announce",lease,1024)
                        # Learn signed contact announcements via the peer's keyed lookup.
                        answer = query_peer(peer, known[peer], uid)
                        for other, addr in answer["closer"].items():
                            if other not in known and other != uid:
                                seed_values(other, addr)
                                candidate = bean_events.call(addr,"mesh.self",{})
                                require(identity_id(candidate["body"]["key"]) == other, "wrong contact")
                                self.receive(candidate)
                    except PEER_ERRORS:
                        continue
            except PEER_ERRORS as error:
                print("beans: mesh announcement:", error, file=sys.stderr)
            stop.wait(60)


def query_peer(uid, origin, target):
    envelope = bean_events.call(origin,"mesh.find",{"target":target})
    body = envelope["body"]
    verify_signature(body, envelope["signature"], uid, MESH_NS)
    require(body["target"] == target, "wrong lookup target")
    return body


def discover(peers, publisher, package):
    target = package_key(publisher, package)
    pending = dict(peers)
    visited = set()
    releases = {}
    for _ in range(MAX_VISITS):
        if not pending:
            break
        uid = closest(pending, target, 1)[0]
        url = pending.pop(uid)
        visited.add(uid)
        try:
            answer = query_peer(uid, url, target)
            for group in ("providers", "closer"):
                for peer, origin in answer[group].items():
                    seed_values(peer, origin)
                    if peer not in visited:
                        pending.setdefault(peer, origin)
            for record_hash in answer["records"]:
                require(DIGEST.fullmatch(record_hash), "invalid record hash")
                raw = bean_events.object_bytes(url,record_hash,MAX_MANIFEST)
                require(digest(raw) == record_hash, "incorrect release record bytes")
                record = json.loads(raw)
                body = record["body"]
                verify_signature(body, record["signature"], publisher, RELEASE_NS)
                require(body["package"] == package and DIGEST.fullmatch(body["bundle"]) and
                        re.fullmatch(r"[0-9a-f]{40}", body["commit"]), "invalid package release")
                tag = token(body["tag"])
                previous, origins = releases.setdefault(tag, (body, []))
                if previous != body:
                    raise RuntimeError("publisher signed conflicting records for " + tag)
                origins.append(url)
        except PEER_ERRORS:
            continue
    require(releases, "no verified release found for this publisher and package")
    return releases


def load_remote(url):
    parts = urlsplit(url)
    require(parts.scheme == "beans" and not parts.query and not parts.fragment, "invalid Beans URL")
    alias = token(parts.netloc)
    package = token(parts.path[1:]) if parts.path else alias
    if DIGEST.fullmatch(alias):
        publisher = alias
    else:
        pins = json.loads((ROOT / "beans-pins.json").read_text())
        publisher = pins[alias]
        require(DIGEST.fullmatch(publisher), "invalid publisher pin")
    with database() as db:
        owner = resolve_identity(db, os.environ.get("BEANS_IDENTITY"))
        peers = seeds(db, owner["id"])
    require(peers, "configure a bootstrap peer with beans seed")
    return discover(peers, publisher, package)


def serve_git(url):
    # Git may start the helper inside Lake's dependency checkout.
    global ROOT, STATE
    start = Path.cwd().resolve()
    if "BEANS_PROJECT" in os.environ:
        ROOT = Path(os.environ["BEANS_PROJECT"]).resolve()
    else:
        # Lake fetches within .lake/packages; pins belong to the consuming project.
        project = next((p.parent for p in (start, *start.parents) if p.name == ".lake"), start)
        ROOT = next((p for p in (project, *project.parents) if (state_dir(p) / "store.sqlite3").is_file()), None)
    require(ROOT is not None and (state_dir(ROOT) / "store.sqlite3").is_file(),
            "no Beans project found; set BEANS_PROJECT to the consuming project")
    STATE = state_dir(ROOT)
    if url.startswith("bean://"):
        initialize(False)
        import sprout_git
        return sprout_git.serve(url[len("bean://"):])
    for line in sys.stdin.buffer:
        command = line.rstrip(b"\r\n")
        if command == b"capabilities":
            print("connect\n", flush=True)
        elif command == b"connect git-upload-pack":
            releases = load_remote(url)
            # Never let the caller's GIT_DIR or object-directory settings redirect writes.
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            with tempfile.TemporaryDirectory() as tmp:
                git("init", "--bare", "-q", tmp, env=env)
                bundle = Path(tmp) / "input.bundle"
                for tag, (body, origins) in sorted(releases.items()):
                    for origin in origins:
                        try:
                            data = bean_events.object_bytes(origin,body["bundle"],MAX_OBJECT)
                            require(digest(data) == body["bundle"], "incorrect bundle hash")
                            break
                        except PEER_ERRORS:
                            continue
                    else:
                        raise ValueError("no seeder supplied the verified bundle for " + tag)
                    bundle.write_bytes(data)
                    head = git("bundle", "list-heads", str(bundle), cwd=tmp, env=env)
                    require(head == body["commit"] + " refs/heads/release", "bundle commit mismatch")
                    git("-c", "fetch.fsckObjects=true", "fetch", "-q", "--no-tags", str(bundle),
                        "refs/heads/release:refs/tags/" + tag, cwd=tmp, env=env)
                git("update-ref", "refs/heads/main", releases[sorted(releases)[-1]][0]["commit"],
                    cwd=tmp, env=env)
                git("symbolic-ref", "HEAD", "refs/heads/main", cwd=tmp, env=env)
                print("", flush=True)
                subprocess.run(["git", "upload-pack", tmp], env=env, check=True)
            return
        elif not command:
            return
        else:
            raise ValueError("unsupported Git helper command")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, pattern, *args):
        if not getattr(self.server, "terminal_client", False):
            super().log_message(pattern, *args)

    def do_POST(self):
        if self.path.startswith("/node/ui/") and not self.server.workspace_enabled:
            return self.send_error(404)
        if self.path in ("/node/events","/node/peer-events","/node/relay") or self.path.startswith("/node/ui/"):
            import node_ui
            return node_ui.handle(self, True)
        if self.path in ("/proof/submit", "/proof/invoke"):
            if not self.server.serve_proofs:
                return self.send_error(404)
            import bounties
            return bounties.handle_post(self)
        if self.path != "/mesh/announce":
            return self.send_error(404)
        try:
            size = int(self.headers.get("Content-Length", 0))
            require(0 < size <= MAX_MANIFEST, "invalid announcement length")
            self.connection.settimeout(10)
            bean_events.dispatch(self.server,bean_events.event("mesh.announce",json.loads(self.rfile.read(size))))
        except PEER_ERRORS:
            return self.send_error(400)
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.path in ("/", "/style.css", "/app.js", "/event-channel.js", "/katex.js", "/markdown.js"):
            if not self.server.workspace_enabled:
                return self.send_error(404)
            import node_ui
            return node_ui.handle(self, False)
        if self.path == "/inventory":
            kind,args = "inventory.get",{}
        elif self.path.startswith("/mesh/find/"):
            kind,args = "mesh.find",{"target":self.path[11:]}
        elif self.path == "/mesh/self":
            kind,args = "mesh.self",{}
        elif self.path.startswith("/objects/"):
            kind,args = "object.get",{"hash":self.path[9:]}
        else:
            return self.send_error(404)
        try:
            result = bean_events.dispatch(self.server,bean_events.event(kind,args))
        except PEER_ERRORS:
            return self.send_error(404)
        if kind == "object.get":
            data,kind = base64.b64decode(result["bytes"]), "application/octet-stream"
        else:
            data,kind = pack(result),"application/json"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url, limit, timeout=10):
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(url, timeout=timeout) as response:
        data = response.read(limit + 1)
    require(len(data) <= limit, "peer response too large")
    return data


def sync_peer(uid, name):
    with database() as db:
        owner = resolve_identity(db, name)["id"]
        url = seeds(db, owner).get(uid)
    require(url, "add this seed peer first")
    index = verify_manifest(bean_events.call(url,"inventory.get",{}), uid)
    # Only mirror original publications so replicas do not recursively copy caches.
    index = {path: h for path, h in index.items() if not path.startswith(("seeds/", "cap-seeds/"))}
    # Keep peer-authored names separate from our own publications.
    with tempfile.TemporaryDirectory() as directory:
        for h in set(index.values()):
            data = bean_events.object_bytes(url,h,MAX_OBJECT)
            require(digest(data) == h, "peer returned incorrect object bytes")
            (Path(directory) / h).write_bytes(data)
        with database(True) as db:
            require(seeds(db, owner).get(uid) == url, "seed configuration changed")
            prefix = "seeds/" + uid + "/"
            db.execute("DELETE FROM files WHERE owner=? AND substr(path,1,?)=?",
                       (owner, len(prefix), prefix))
            for path, h in index.items():
                store(db, owner, file_name(prefix + path), (Path(directory) / h).read_bytes())
    print("Synced", uid)


def export_user(db, user, target):
    index = files(db, user["id"])
    objects = {}
    for h in set(index.values()):
        data = db.execute("SELECT data FROM objects WHERE hash=?", (h,)).fetchone()[0]
        objects[h] = base64.b64encode(data).decode()
    backup = {"format": "beans-identity-v1", "name": user["name"], "key": user["pub"],
              "secret": user["secret"], "seeds": seeds(db, user["id"]),
              "files": index, "objects": objects}
    mail_key = db.execute("SELECT keys FROM mail_keys WHERE owner=?",(user["id"],)).fetchone()
    if mail_key:
        backup["mail_key"] = mail_key[0].hex()
    backup["inbox"] = [[mid,json.loads(offer),base64.b64encode(data).decode()] for mid,offer,data in
                       db.execute("SELECT id,offer,payload FROM mail_inbox WHERE owner=?",(user["id"],))]
    backup["groups"] = [json.loads(r[0]) for r in db.execute("SELECT state FROM replicas WHERE owner=?", (user["id"],))]
    backup["history_settings"]=[r[0] for r in db.execute("SELECT gid FROM history_settings WHERE owner=?",(user["id"],))]
    backup["history_cache"]=[[gid,i,n,json.loads(raw)] for gid,i,n,raw in db.execute(
        "SELECT gid,id,generation,data FROM history_cache WHERE owner=?",(user["id"],))]
    backup["proof_records"] = [list(r) for r in db.execute(
        "SELECT kind,id,data FROM proof_private WHERE owner=? AND kind='response'", (user["id"],))]
    with open(target, "xb") as out:
        out.write(pack(backup))


def import_user(db, target, name):
    b = json.loads(Path(target).read_bytes())
    require(b["format"] == "beans-identity-v1", "unsupported backup format")
    label = name or b["name"]
    validate_name(label)
    with key_file(b["secret"]) as path:
        pub = public_key(path)
    require(b["key"] == pub, "public and private keys do not match")
    uid = identity_id(pub)
    index = checked_files(b["files"])
    require(set(b["objects"]) == set(index.values()), "incomplete backup object index")
    add_user(db, label, pub, b["secret"])
    import groups
    restored = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    for state in b.get("groups", []):
        groups.merge(db, restored, groups.hashed(state["charter"]), state, joining=True)
    for gid in b.get("history_settings",[]):
        require(groups.read(db,uid,gid),"unknown cached group")
        db.execute("INSERT OR IGNORE INTO history_settings VALUES(?,?)",(uid,gid))
    for gid,i,n,entry in b.get("history_cache",[]):
        state=groups.read(db,uid,gid)
        event=entry["event"]
        require(state and type(n) is int and 0<n<=groups.history.generation(state) and
                groups.hashed(event)==i and event["body"]["group"]==gid and
                groups.signer("event",event) in state["charter"]["body"]["members"],"invalid history cache")
        ns="approval" if event["body"].get("review")=="explicit-v1" else "vote"
        for voter,v in entry["votes"].items():
            require(voter in state["charter"]["body"]["members"] and groups.signer(ns,v)==voter and
                    v["body"]["group"]==gid and v["body"]["event"]==i,"invalid cached signature")
        db.execute("INSERT INTO history_cache VALUES(?,?,?,?,?)",(uid,gid,i,n,pack(entry)))
    if "mail_key" in b:
        keys = bytes.fromhex(b["mail_key"])
        require(len(keys)==64,"invalid mailbox key")
        db.execute("INSERT INTO mail_keys VALUES(?,?)",(uid,keys))
    for mid, offer, encoded in b.get("inbox",[]):
        payload = base64.b64decode(encoded,validate=True)
        bean_events.checked_delivery(uid,mid,offer,payload)
        db.execute("INSERT INTO mail_inbox VALUES(?,?,?,?)",(uid,mid,pack(offer),payload))
    for kind, rid, data in b.get("proof_records", []):
        require(kind == "response" and digest(pack(json.loads(data))) == rid, "invalid saved response")
        db.execute("INSERT INTO proof_private VALUES(?,?,?,?)", (uid, kind, rid, data))
    for peer, url in b["seeds"].items():
        db.execute("INSERT INTO seeds VALUES(?,?,?)", (uid, *seed_values(peer, url)))
    for path, h in index.items():
        data = base64.b64decode(b["objects"][h], validate=True)
        require(len(data) <= MAX_OBJECT and digest(data) == h, "invalid backup object")
        # A restored interface needs a new executable binding on this machine.
        if path.startswith("proofs/handlers/"):
            path = path.replace("proofs/handlers/", "proofs/inactive-handlers/", 1)
        if path.startswith("cap-seeds/"):
            parts = path.split("/")
            state = groups.read(db, uid, parts[1]) if len(parts) == 4 else None
            event = groups.active_seeds(state).get(parts[2]) if state else None
            require(event and ((event["kind"] == "seed" and parts[3] == "object" and event["object"] == h)
                    or (event["kind"] == "markdown" and parts[3] == "note.md" and digest(event["text"].encode()) == h)),
                    "unapproved capability seed in backup")
        store(db, uid, path, data)


def picker(default_name):
    with database() as db:
        current = resolve_identity(db, default_name)["name"]
        users = db.execute("SELECT id,name FROM users ORDER BY name").fetchall()
    for i, u in enumerate(users, 1):
        mark = " (default for this invocation)" if u["name"] == current else ""
        print(f"{i}. {u['name']} {u['id']}{mark}", file=sys.stderr)
    print("Identity number, or n for new [accept default]: ", file=sys.stderr, end="", flush=True)
    choice = input().strip()
    if choice.lower() == "n":
        print("New identity name: ", file=sys.stderr, end="", flush=True)
        name = input().strip()
        with database(True) as db:
            create(db, name)
        return name
    if choice:
        require(choice.isdigit() and 1 <= int(choice) <= len(users), "invalid selection")
        return users[int(choice) - 1]["name"]
    return current


def main():
    parser = argparse.ArgumentParser(prog="lake exe beans")
    parser.add_argument("--identity", default=os.environ.get("BEANS_IDENTITY"),
                        help="identity name (defaults to BEANS_IDENTITY or first created)")
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--advertise", help="reachable origin to announce to the mesh")
    parser.add_argument("--port", type=int)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--web", action="store_true", help="open the browser workspace")
    modes.add_argument("--gui", action="store_true", help="open the Tauri desktop window")
    subs = parser.add_subparsers(dest="cmd")
    for cmd, params in {"install-desktop": [], "serve": [], "list": [], "pick": [], "new": ["name"],
                        "export": ["file"], "import": ["file"],
                        "publish": ["path"], "status": [], "seed": ["id", "url"],
                        "release": ["package", "tag"], "pin": ["alias", "id"],
                        "sync": ["id"], "checkout": ["path"]}.items():
        sub = subs.add_parser(cmd)
        for p in params:
            sub.add_argument(p)
        if cmd == "serve":
            sub.add_argument("--relay-only", action="store_true", help=argparse.SUPPRESS)  # compatibility with deployed units
            sub.add_argument("--event-port",type=int,help="also serve length-prefixed JSON events over TCP")
            sub.add_argument("--workspace",action="store_true",help="also provide the local workspace UI")
        if cmd == "import":
            sub.add_argument("--name", help="local name for the restored identity")
    import bounties
    bounties.arguments(subs)
    bean_events.arguments(subs)
    parser.add_argument("--forward", action="store_true", help="automatically refer matching public beans")
    parser.add_argument("--serve-proofs",action="store_true",help="accept peer proof submissions and invoke registered local handlers")
    parser.add_argument("--sync-sprouts",action="store_true",help="accept member pushes and automatically validate and synchronize joined sprouts")
    a = parser.parse_args()
    relay_only = getattr(a,"relay_only",False)
    if relay_only and (a.forward or a.serve_proofs or a.sync_sprouts or a.workspace):
        parser.error("--relay-only conflicts with workspace or peer execution options")
    import clients
    if (a.gui or a.web) and a.cmd is not None:
        parser.error("--web and --gui are standalone launch modes")
    if a.cmd == "install-desktop":
        clients.install_desktop()
        return
    initialize(create_default=a.cmd != "import")
    if a.cmd in (None, "serve"):
        workspace = (getattr(a,"workspace",False) or a.sync_sprouts or a.gui or a.web
                     or (a.cmd is None and sys.stdin.isatty()))
        name = a.identity
        if name is None and sys.stdin.isatty() and not a.gui and not a.web:
            with database() as db:
                multiple = db.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 1
            if multiple:
                name = picker(None)
        with database() as db:
            user = resolve_identity(db, name)
        def configure(server, stop, user=user, primary=True):
            server.workspace_enabled = workspace
            server.serve_proofs = primary and a.serve_proofs
            server.sync_sprouts = a.sync_sprouts
            server.capabilities = list(RELAY_CAPS)
            if workspace:
                server.capabilities.extend(["signed-releases","forward-bounty-search","markdown-notes"])
            if server.sync_sprouts:
                server.capabilities.append("group-replication")
            if server.serve_proofs:
                server.capabilities.append("proof-bounties-v1")
            server.identity_id = user["id"]
            if primary: print(f"Serving as {user['name']} ({user['id']})", file=sys.stderr)
            if primary: print(f"Beans listening on {a.bind}:{server.server_port}", flush=True)
            server.mesh = Mesh()
            import node_ui
            server.seen = {}
            server.seen_lock = threading.Lock()
            server.relay_slots = threading.BoundedSemaphore(12)
            server.ui_slots = threading.BoundedSemaphore(8)
            if workspace:
                server.box_keys = node_ui.replication.box(0)
                require(len(server.box_keys)==64,"packaged encryption unavailable")
            if server.sync_sprouts:
                threading.Thread(target=node_ui.sync_loop, args=(server, stop), daemon=True).start()
            if server.serve_proofs:
                server.proof_slots = threading.BoundedSemaphore(2)
            server.forward_proofs = a.forward and primary
            if server.forward_proofs:
                threading.Thread(target=bounties.forward_loop, args=(user, stop), daemon=True).start()
            if primary:
                threading.Thread(target=bean_events.expiry_loop,args=(stop,),daemon=True).start()
            if primary and getattr(a,"event_port",None) is not None:
                bean_events.start_tcp(server,a.event_port,stop)
            if a.advertise and primary:
                _, origin = seed_values(user["id"], a.advertise)
                if urlsplit(origin).port == 0:
                    origin = origin[:-1] + str(server.server_port)
                threading.Thread(target=server.mesh.announce, args=(user["id"], origin, stop),
                                 daemon=True).start()
        clients.start(a, user, ThreadingHTTPServer, Handler, configure)
    elif a.cmd == "mail":
        with database() as db:
            user = resolve_identity(db,a.identity)
        print(json.dumps(bean_events.command(a,user)))
    elif hasattr(a, "proof_action"):
        with database() as db:
            user = resolve_identity(db, a.identity)
        bounties.command(a, user)
    elif a.cmd == "pick":
        print(picker(a.identity))
    elif a.cmd == "sync":
        sync_peer(a.id, a.identity)
    else:
        with database(a.cmd in ("new", "import", "publish", "seed", "release", "pin")) as db:
            if a.cmd not in ("new", "import", "list"):
                u = resolve_identity(db, a.identity)
            if a.cmd == "new":
                create(db, a.name)
            elif a.cmd == "list":
                for row in db.execute("SELECT id,name FROM users ORDER BY name"):
                    print(row["name"], row["id"])
            elif a.cmd == "export":
                export_user(db, u, ROOT / a.file)
            elif a.cmd == "import":
                import_user(db, ROOT / a.file, a.name)
            elif a.cmd == "release":
                publish_release(db, u, a.package, a.tag)
            elif a.cmd == "pin":
                alias = token(a.alias)
                require(DIGEST.fullmatch(a.id), "invalid publisher ID")
                path = ROOT / "beans-pins.json"
                pins = json.loads(path.read_text()) if path.exists() else {}
                require(pins.get(alias, a.id) == a.id, "alias already pinned to another publisher")
                pins[alias] = a.id
                with tempfile.NamedTemporaryFile(mode="w", dir=ROOT, delete=False) as out:
                    json.dump(pins, out, indent=2, sort_keys=True)
                    out.write("\n")
                os.replace(out.name, path)
            elif a.cmd == "publish":
                path = file_name(a.path)
                require(path != "profiles/current.json" and not path.startswith(("seeds/", "releases/", "proofs/", "note-index/", "cap-seeds/", "sprout-git/")), "reserved storage path")
                src = ROOT / path
                require(src.resolve() == src and src.is_file(), "expected a local regular file")
                with src.open("rb") as inp:
                    data = inp.read(MAX_OBJECT + 1)
                require(len(data) <= MAX_OBJECT, "file exceeds 16 MiB")
                print(store(db, u["id"], path, data))
            elif a.cmd == "checkout":
                path = file_name(a.path)
                row = db.execute("SELECT data FROM files JOIN objects USING(hash) "
                                 "WHERE owner=? AND path=?", (u["id"], path)).fetchone()
                require(row, "unknown file")
                dst = ROOT / path
                require(dst.resolve() == dst, "destination traverses a symlink")
                dst.parent.mkdir(parents=True, exist_ok=True)
                with dst.open("xb") as out:
                    out.write(row[0])
            elif a.cmd == "seed":
                db.execute("INSERT OR REPLACE INTO seeds VALUES(?,?,?)",
                           (u["id"], *seed_values(a.id, a.url)))
            elif a.cmd == "status":
                print(json.dumps({"name": u["name"], "id": u["id"], "capabilities": CAPS,
                                  "seeds": seeds(db, u["id"]), "files": files(db, u["id"])},
                                 indent=2))


def entry():
    try:
        if sys.argv[1:2] == ["remote-helper"] and len(sys.argv) == 4:
            serve_git(sys.argv[3])
        else:
            main()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError, AttributeError,
            EOFError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit("beans: " + str(error))


if __name__ == "__main__":
    entry()
