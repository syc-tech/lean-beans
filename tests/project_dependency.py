"""Install the committed package into a separate Lake project and clone a sibling sprout."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from unittest.mock import patch

import identities
from workspace import action

SOURCE = Path(__file__).resolve().parents[1]


def test_dependency():
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        host = root / "host"
        host.mkdir()
        env = dict(os.environ, BEANS_NO_DEFAULT_PEER="1")
        def run(*args, **extra):
            return subprocess.run(args, cwd=host, env=dict(env, **extra), capture_output=True,
                                  text=True, check=True, timeout=180).stdout.strip()

        (host/"lean-toolchain").write_bytes((SOURCE/"lean-toolchain").read_bytes())
        (host/"Main.lean").write_text('def main : IO Unit := IO.println "host application"\n')
        rev = subprocess.check_output(["git","rev-parse","HEAD"],cwd=SOURCE,text=True).strip()
        (host/"lakefile.toml").write_text(f'''name = "consumer"
[[lean_exe]]
name = "host"
root = "Main"
[[require]]
name = "lean-beans"
git = "{SOURCE.as_uri()}"
rev = "{rev}"
''')
        run("git","init","-q")
        run("lake","update","lean-beans")
        assert run("lake","exe","host") == "host application"
        uid=json.loads(run("lake","exe","lean-beans/beans","status"))["id"]
        assert (host/".leanbeans/store.sqlite3").is_file()
        run("git","check-ignore","-q",".leanbeans/store.sqlite3")
        assert set(host.glob("*.lean")) == {host/"Main.lean"}
        dep = host/".lake/packages/lean-beans"
        assert not (dep/".leanbeans").exists()
        with patch.object(identities,"EXE",dep/".lake/build/bin/beans"), identities.server(host,"default",workspace=True) as url:
            gid=action(url,"workspace")["personal"]
        run("lake","build","lean-beans/git-remote-bean")
        run("lake","env","git","clone",f"bean://{gid}/{uid}","../my-sprout", BEANS_PROJECT=str(host))
        run("lake","env","git","-C","../my-sprout","fetch",BEANS_PROJECT=str(host))
        assert (root/"my-sprout/.git").is_dir()
        print("Verified Lake dependency, host Main, private ignored state and sibling checkout.")


if __name__ == "__main__":
    test_dependency()
