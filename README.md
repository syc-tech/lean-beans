# Lean Beans

## First run on macOS or Linux

1. Install Lean and Lake using the [Lean installation guide](https://lean-lang.org/install/). You also need Python 3.9 or newer, Git, OpenSSH with `ssh-keygen` and `ssh-keygen -Y sign` support, and a C compiler (`cc`).
2. Unzip the Beans source bundle into a folder you want to keep. Open a terminal in the folder containing `lakefile.lean` and run:

   ```sh
   lake exe beans --web
   ```

3. Keep the terminal running while you use the browser. The first launch builds Beans and automatically creates a local account called **default** with its own Ed25519 key. Starting again in the same project reuses that key. To set a display name, open **Home → Profile**, choose **Stage profile**, then **Commit → Commit changes**.

To join someone’s sprout, give its founder the public fingerprint from `lake exe beans list` in a second terminal in the same folder. The founder includes it when creating the sprout and gives you an invitation plus a reachable peer fingerprint and URL. Add that peer with `lake exe beans seed PEER_FINGERPRINT PEER_URL`, then open **Sprouts → Join a sprout**, paste the invitation, stage membership and commit.

Run `lake exe beans` in a terminal to open the keyboard-driven workspace. Use ↑/↓ or j/k to select, Enter to open, and q or Esc to go back. First launch generates an Ed25519 identity; with several identities the terminal offers a picker. Clients share the local node API.

| Command | Client |
| --- | --- |
| `lake exe beans` | Terminal workspace |
| `lake exe beans --web` | Workspace in the default browser |
| `lake exe beans --gui` | Native Tauri window |
| `lake exe beans serve` | Headless mesh relay and object server (default) |
| `lake exe beans serve --workspace` | Headless peer with a loopback workspace |
| `lake exe beans install-desktop` | Install a desktop launcher and a Lake project in `~/.leanbeans` |

Use `beans` directly when the build's `.lake/build/bin` directory is on your PATH. By default clients use loopback port 7331. They reuse a matching project's running node after checking its signed identity and project path. If the default port is occupied by another project, a client starts its own node on an available port. An explicit `--port` is respected. Quitting a TUI or closing a native window stops a node started by that client. A browser client that starts a node keeps running until Ctrl-C. Invoking Beans with redirected input and no client flag retains the headless behavior.

## Sub-sprouts

Open a sprout’s **Sub-sprouts** tab, or open **Tasks & bounties** and choose **Create sub-sprout** on an approved task. Name the child, select its members from the parent roster, and commit the staged change in the parent. Each parent member reviews the link. Once everyone approves, invited members can open the child or stage membership from the link and commit it in Home.

Each child has its own tasks, notes, approvals, and points. Its parent link records the originating sprout and, when applicable, the task. A child can have sub-sprouts of its own.

## Five-minute browser demo

From this checkout, run `python3 tests/demo.py --open` on macOS or Linux with Lake, Python 3 and OpenSSH installed. The launcher builds Beans and opens three browser tabs backed by fresh temporary projects on loopback ports. The terminal labels each URL. Omit `--open` to open the URLs yourself. Ctrl-C stops the nodes and removes their disposable identities.

**Bea** issues the bounty, **Ari** submits the proof, and **Sam** observes the public mesh. Bea and Ari already belong to **Proof workshop**. Its ten-point bounty, **Prove the identity implication**, starts approved inside the sprout. Sam reaches Bea through Ari.

For each publication, proof submission, or acceptance below, open **Commit** at the top, review the staged diff, and choose **Commit changes**. Each account has its own staging area.

1. In Sam’s **Bounties & open tasks**, search for **identity implication**. Three nodes respond and the search is empty.
2. In Bea’s **Sprouts → Proof workshop → Tasks & bounties**, choose **Propose mesh publication**. The task names Ari as the outstanding signer.
3. In Ari’s sprout, choose **Tasks & bounties → Sync group → Publish bounty**, then **Sync group** again. Repeat Sam’s search to see the public bounty.
4. In Ari’s **Tasks & bounties → Submit a proof**, try `True.intro`. Lean rejects it. Submit `fun P => fun p => p` for the goal `forall (P : Prop), P -> P`.
5. In Bea’s sprout, choose **Sync group → Tasks & bounties → Accept proof**, then **Sync group → Points**. Ari has 10 points and a 100% share. Repeat Sam’s search and the open bounty is gone.

The automated rehearsal runs these interactions in a fresh Chrome session. With Google Chrome installed, install `playwright==1.56.0` into a Python virtual environment and run `python tests/browser_demo.py` from that environment. Playwright is needed only for the automated rehearsal.

**Home** groups the current account’s activity, authored objects, requests, files and sprouts. Use the global account menu to switch between identities in the current project. Browser tabs remember their own selection. The original node keeps serving its launch identity, and the selected account has its own peer and replication context. The web and desktop clients share this interface.

Home also has a personal sprout for tasks and notes. **Home → Sprouts** lists memberships. The global **Sprouts** directory also discovers groups with published notes, seeded objects, open tasks, or Git repositories. Create and join each open a dedicated form. Edit your display name and description in **Home → Profile**. **People** lists published profiles. In **Sprouts → [sprout] → Profile**, members can edit the same two fields for their group and review it through the same unanimous approval process as other shared changes.

The top **Commit** button reviews the active account’s changes for the sprout you are viewing. Home uses your personal sprout. Enter a project-relative path to stage a snapshot, then check the files and actions to send together. Unchecked entries stay staged. The selected files form one Git proposal. When a shared sprout approves that proposal, you can push another file commit on top. The terminal offers **Staged changes** inside Home and each sprout.

### Desktop setup

The first native launch builds the locked Rust/Tauri source when a matching `beans-window` executable is unavailable. Source builds require Cargo and the [Tauri platform prerequisites](https://v2.tauri.app/start/prerequisites/). To prebuild in this checkout, run `cargo build --release --locked --manifest-path desktop/Cargo.toml --target-dir .lake/desktop-target`. For binary distribution, place a build for the target OS/architecture beside the Lake executable. The prebuilt path runs without Cargo.

On macOS, `install-desktop` creates `~/Applications/Beans.app`; Linux uses the user's applications menu and Windows uses a Start Menu launcher. Each launches `lake exe beans --gui` in the installed `~/.leanbeans` project. That project has a pinned toolchain and its own `.beans/` identity database. Updates preserve the database. Existing identity backups can be imported from inside the installed project. The installed client requires Lake, its Lean toolchain, Python 3 and OpenSSH.

The Lean executable embeds a Python 3.9+ service. It uses SQLite from Python's standard library and OpenSSH's `ssh-keygen` with SSH signature support. Keys, seed preferences, and published and replicated objects live under `.beans/` in the working project.

## Identities and backups

Choose a name for a single command with the global option `--identity alice`, or set `BEANS_IDENTITY` in a shell so its child processes inherit that selection. An explicit option takes precedence.

```sh
lake exe beans list
lake exe beans new alice
export BEANS_IDENTITY="$(lake exe beans pick)"
lake exe beans --identity alice --port 7444
lake exe beans status
lake exe beans export ./alice.beans
lake exe beans import ./alice.beans
```

Relative backup paths are resolved from the current project directory. Export saves the selected identity's private key, public key, label, seed list, file index, and all indexed object bytes to a new owner-only file. **The backup contains the unencrypted private key.** Store it privately. Import restores that identity in the receiving project. Existing identities and backup files are protected from overwrites. If a different key already uses the same local name, use `import ./alice.beans --name another-name`.

## Publish and seed

On the publishing node, run `lake exe beans publish path/to/file` to publish a snapshot of a project file (up to 16 MiB). Run `lake exe beans status` for its identity ID. Each identity advertises the built-in signed-inventory and object-serving capabilities.

On a second node, set the publisher's identity ID and reachable origin:

```sh
lake exe beans seed "$PEER_ID" "$PEER_URL"
lake exe beans sync "$PEER_ID"
lake exe beans checkout "seeds/$PEER_ID/path/to/file"
```

Sync checks the signed inventory against the configured peer identity, verifies each object's SHA-256 digest, then replaces the locally served replica of that peer's publications in one transaction. Checkout writes a new project file and refuses to overwrite an existing one. Re-run publish and sync to distribute changes.

New accounts start with the public bootstrap peer at `http://bootstrap.leanbeans.dev:7331`. In the web or desktop client, open **Home → Peer servers**. In the terminal, choose **Peer servers** from Home. Add a server by fingerprint and URL, edit an address, remove a peer, or restore the default. Settings apply immediately to the selected account and travel with its identity backup. An empty list stays empty. Removing a configured server still allows ordinary mesh discovery. For an isolated project, set `BEANS_NO_DEFAULT_PEER=1` before first launch. Object synchronization is on demand. The HTTP endpoints are public reads of the server identity's signed inventory (`/inventory`) and advertised object bytes (`/objects/<sha256>`). Two servers can share the same project database and serve different identities on different ports. Network access beyond localhost requires a reachable bind address. The protocol authenticates the inventory signer and file contents. It does not provide encrypted transport or inventory freshness over plain HTTP.

On a public bootstrap host, run `beans serve` with the desired bind and advertise options before `serve`. The signed inventory advertises `mesh-relay-v1`. The process serves indexed object bytes, participates in mesh discovery, and forwards signed mesh queries, including sealed messages addressed to other members. It disables the workspace API, proof endpoints, local mesh handlers and sprout synchronization. Existing replicas are left on disk and are not resumed by this process. To seed an authorized source, the operator configures its fingerprint and runs `beans sync PEER_ID` in the same project under the serving identity. Mirrored bytes are checked against the signed inventory and their hashes. A seed need not join a sprout.

A TUI, browser or desktop launch opens the local workspace. **Sync group**, joining a sprout, and committing changes can validate incoming member data locally. To opt into unattended validation of joined sprouts and incoming member pushes, run `lake exe beans --sync-sprouts --web` or `lake exe beans --sync-sprouts serve`. Workspace and sync access do not enable the standalone proof endpoints. To accept legacy bounty responses and run explicitly configured private handlers for peers, use `lake exe beans --serve-proofs serve` under the intended provider identity. `--forward` separately opts into checking and forwarding public bounty matches.

## Sprout Git remotes

A sprout’s ID is the SHA-256 digest of its signed founding charter. That ID binds the founder, membership and charter nonce. Members keep independent Ed25519 signing keys. A unanimous certificate authorizes each protected branch change.

Run `lake build` and add `$PWD/.lake/build/bin` to `PATH` in the Beans checkout. Set `BEANS_PROJECT` to the absolute path of the workspace containing your identity and peers when running Git outside it.

```sh
git clone bean://<sprout-id> workshop
cd workshop
# Edit files, then stage and commit them with Git.
git push origin HEAD:refs/heads/proposals/my-change
```

For direct Git commands in a multi-account project, set `BEANS_IDENTITY` to the local account name for that invocation. In the UI the active account supplies the signer.

A push creates a named proposal. Open the proposed commit in the sprout’s **Object tree**, review its diff, and choose **Merge commit**. After every member approves, `git fetch origin` exposes the approved commit on `origin/main`. Direct pushes to main, force-updating an existing proposal, and deletion pushes are rejected. Start a fresh proposals branch from the approved tip for each change. Members must agree on a single successor of a given tip. This prototype accepts a self-contained Git pack of up to 1 MiB per push.

Member clones also expose **sprout**, a snapshot of approved signed objects, plus individual **events/** and **reviews/** refs for inspecting changes with `git show`. A checkpoint starts a new Git projection for retained application state. Your own Git checkout can keep earlier commits.

From the commit object, members can separately approve publishing an exact code commit and all its Git ancestors. A nonmember can clone the public address `bean://<sprout-id>` using a configured local node (default `http://127.0.0.1:7331`, or set `BEANS_NODE`). Public clones see the approved public main branch. An ordinary seed can mirror and serve its signed publication after `beans sync`. An unpublished commit may still be part of a later commit’s public ancestry. The plural `beans://` scheme below continues to resolve pinned package releases.

## Distribute Lake packages over Beans

Build the executables in the Beans checkout and put their directory on the shell's search path. Run this once per shell, or install the binaries somewhere already on `PATH`.

```sh
lake build
export PATH="$PWD/.lake/build/bin:$PATH"
```

**Publisher.** In the Git repository containing your Lake package, commit the files to distribute. Publish the current commit under a fresh release tag and start serving it.

```sh
beans release geometry v1.2.0
beans status
beans --bind 0.0.0.0 --port 7331 --advertise http://publisher.lan:7331
```

Use your own reachable hostname in place of `publisher.lan`. The release contains the commit's reachable Git history, with a 16 MiB limit on the resulting bundle. The package name should match the package's Lake configuration. Release tags are immutable in the publisher's store. Release data travels with ordinary Beans seeds and identity backups.

**Seeder.** From another node's project, copy the publisher's objects while the publisher is reachable. Add the bootstrap peer so the seeder can announce the packages it holds.

```sh
beans seed "$PUBLISHER_ID" http://publisher.lan:7331
beans sync "$PUBLISHER_ID"
beans seed "$BOOTSTRAP_ID" http://bootstrap.lan:7331
beans --bind 0.0.0.0 --port 7331 --advertise http://seeder.lan:7331
```

The bootstrap peer is another running Beans server. Start it with a reachable bind address. Once the seeder announces, a consumer that knows only the bootstrap address and its identity can find the replica even after the publisher goes offline. Advertised nodes send signed, expiring provider announcements to bootstrap peers and known peers close to the package key by XOR distance. Clients follow provider records and nearest-peer referrals, visiting up to 64 nodes per lookup. Reachable peer addresses and a live copy of the release are required. Joining and discovery use HTTP and assume network connectivity between peers.

**Consumer.** In the consuming Lake project, configure a bootstrap contact for the selected identity. Pin the publisher ID obtained from the publisher. Commit the generated `beans-pins.json` alongside the lakefile so collaborators resolve aliases to the same keys.

```sh
beans seed "$BOOTSTRAP_ID" http://bootstrap.lan:7331
beans pin alice "$PUBLISHER_ID"
```

Add the dependency to `lakefile.toml`:

```toml
[[require]]
name = "geometry"
git = "beans://alice/geometry"
rev = "v1.2.0"
```

Run `lake update` and `lake build`. Lake invokes Git, which finds `git-remote-beans` on `PATH`. The helper checks the publisher's signature on the package, tag, commit, and bundle digest, verifies the downloaded bundle and its advertised commit, and serves the verified objects to Git. Commit `lake-manifest.json` to retain the resolved revision.

For the shorter spelling `beans://geometry`, use `beans pin geometry "$PUBLISHER_ID"`. The full publisher ID can also appear directly in `beans://<publisher-id>/geometry`. For Git invocations outside the consuming workspace, set `BEANS_PROJECT` to its absolute path.

After building Beans, run `python3 tests/releases.py` for the offline-publisher integration test and `python3 tests/identities.py` for identity isolation and backups. Both use temporary projects and loopback servers.

## Proof bounties

A requester signs a goal, its Lean environment, an optional typed input, a reward, and a referral fee in whole credits. The selected identity's server advertises open requests in its signed inventory. Configure peers with `beans seed <identity-id> <origin>`. Use `beans board` locally or `beans board --peer <identity-id>` to read a configured peer's signed offers and acceptances.

### Publish and refer a public bean

In the requester's project, announce a bounty for a reusable proof. The command prints the bounty ID.

```sh
beans bounty 'forall (P : Prop), P -> P' --reward 100 --fee 5
```

In the author's project, publish a signed, checked term. The term is available to peers as a content-addressed object.

```sh
beans term 'forall (P : Prop), P -> P' 'fun P => fun h => h'
```

A referrer can configure both peers and run `beans --forward serve`. Every 15 seconds it polls configured peers for open bounties and public terms, also considering its own published and seeded terms. It checks a candidate at its declared type and checks whether the typed value fulfills the bounty. For an input-bearing bounty it can also try applying a published function to the supplied argument. It sends a signed referral with the original author's signed bean. Use `beans forward` for a single pass.

Run `beans --serve-proofs serve` on the requester to receive peer submissions. The requester inspects signed candidates and chooses one:

```sh
beans responses "$BOUNTY_ID"
beans accept "$BOUNTY_ID" "$RESPONSE_ID"
```

Acceptance closes the bounty atomically and publishes a signed receipt. In this example the receipt allocates 95 credits to the author and 5 to the accepted referrer. A direct private response earns the full reward. Credits describe the agreed allocation. Monetary transfers and escrow would require a separate settlement system.

### Request a private computation

A provider binds an executable on its own machine to a public handler interface. The result type can refer to the argument as `arg`. For example, register an executable that produces a proof that its input equals 3:

```sh
beans handler equals-three Nat 'arg = 3' ./prove-three
beans --serve-proofs serve
```

Beans invokes this operator-selected executable with one JSON object on standard input containing `domain`, `argument`, `goal`, and `bounty`. On success the executable writes a JSON object with a `term` string to standard output. For input `3`, the example program could return `{"term":"Eq.refl arg"}`. It should exit with a nonzero status if it cannot answer. The eight-second execution limit applies to the local executable. Its path and implementation stay on the provider. As a network-facing handler it should process the input expression as data.

With the provider running and configured as a peer, the requester runs:

```sh
bid=$(beans bounty 'arg = 3' --domain Nat --arg 3 --reward 20)
rid=$(beans invoke "$bid" "$PROVIDER_ID" equals-three)
beans responses "$bid"
beans accept "$bid" "$rid"
```

The provider checks the signed request and the result, signs the answer against that bounty ID, and returns it directly. The requester verifies both the provider signature and the term. A signature attests who answered. The proof establishes the result in the specified Lean environment. The submitted private response stays in the requester's local store and identity backup. The signed receipt publishes its digest and credit allocation. The HTTP service uses plaintext unless deployed behind TLS. After restoring a provider backup, register the local executable again to activate its saved interface.

### Proof format and scope

Protocol v1 pins the installed Lean compiler commit and imports `Init`. The checker accepts axiom-free terms in a small expression grammar with identifiers, qualified constants, natural-number literals, application, parentheses, equality, arrows, typed universal binders, and lambdas. Examples include `And P Q -> P`, `forall (n : Nat), n = n`, and `fun n => Eq.refl n`. Bind free propositions explicitly with `forall (P : Prop), ...`. Peers exchange expressions in this grammar. The checker does not execute peer-supplied Lean files, tactics, commands, or imports. Run `python3 tests/bounties.py` after `lake build` for the three-peer integration test.

## Local workspace, groups and documents

Open [the local Beans workspace](http://127.0.0.1:7331/) while `lake exe beans serve --workspace` runs. The browser talks to the local node. **Bounties & open tasks** combines open work in your sprouts with published work discovered through peers. The view reports how many nodes responded and whether the search was partial. Existing CLI proof requests appear in the issuing identity’s one-member `proof-requests` sprout. CLI proof forwarding uses `--forward`.

Open **Profiles** to publish a display name and description for the active identity. The node signs the profile and lists it in its public inventory. Peers can browse profiles through the mesh, including copies served by a seed after synchronization. The directory verifies signatures, identifies authors by key fingerprint, and shows the newest signed revision it finds. The display name can change or match another member's name. Identity backups include the published profile.

In **Sprouts**, create a sprout with its members' public fingerprints. Its charter fixes the roster and gives it a stable ID. Share the invitation from **Members** so invited members can join through the mesh. Built-in services and registered handlers have one-member sprouts. Existing group charters keep their IDs and history.

Open **Tasks & bounties** in a sprout to propose a description, Lean goal, required member signatures and reward. Use `Unit` and submit `Unit.unit` when the signatures themselves attest to the work. A zero reward denotes a task. Once the group approves it, the task appears in members’ open-work views. **Propose mesh publication** starts a separate unanimous vote. Peers verify the signed charter, task and publication before listing it. Publication exposes the task description, goal, reward and roster. Member-to-member replication encrypts the request and reply bodies end to end.

A member submits a Lean term to the task. Each replica checks it against the goal in the pinned Lean environment. Required signers approve that exact submission. Other members automatically acknowledge valid proofs during synchronization. Once a submission has every signature, the task closes. A disconnected replica can show its previous state until it syncs. A completed sprout bounty automatically awards its whole reward in sprout points to the member who submitted the certified proof. Replicas count each bounty once, including older completed bounties. If concurrent branches already certified different submissions, replicas resolve the recipient by the lowest certified proof ID when they sync. Lean clients can import `SproutTask` for the indexed `Beans.Fulfilled` receipt type and supply their verifier predicate.

In **Points**, members can see each balance, its percentage of all issued points in this sprout, and the awards behind it. **Allocate points** proposes issuing additional whole points to one or more members with a stated reason. Balances change when every member signs the same allocation. An empty sprout starts at zero points and every member displays 0%.

Each sprout includes **Notes and modules** and **Members**. Add a Markdown note sub-capability, chat, or package reference. Notes inherit their capability's roster. Within a note, compose a Markdown/LaTeX revision or load a project Markdown file. Selecting **Publish and seed this revision** asks members to authorize serving that exact snapshot. Readers can discover published snapshots in the note library and verify their group charter, module, revision, and unanimous signatures. The library also opens local project files and earlier identity-published notes.

In **Home → Files**, select a published file and a sprout to seed it. In the sprout’s object tree you can also enter a peer object by SHA-256 and source fingerprint. After approval every member can fetch a verified copy and serve it under the capability. **Request stop seeding** removes that authorization once everyone signs. Withdrawal affects the capability's own serving entries; copies published independently may still exist. Each revision is a distinct snapshot with its own authorization.

UI submissions and review decisions are signed when the member commits their staged batch. Members act on the exact change from the object itself. Beans records their decisions using their identity keys. Chat messages automatically collect all members' signatures. Pending revisions stay visible to members, and a withholding or offline member blocks new commits. Members periodically exchange replicas through signed mesh requests. Relay nodes see routing identities, timing and packet sizes. Public searches, approved publications and explicitly seeded objects remain readable. Identity backups include capability history and indexed seeds.

This version supports up to eight members, 12,000 UTF-8 bytes per chat message or document revision, and 16 MiB per seeded object. Mesh requests expire, suppress duplicates, and forward up to four hops and three neighbors per hop. Run `python3 tests/workspace.py` after building for the three-node integration test.

## Retention and object references

**History** shows the last unanimously signed checkpoint, its generation, how many events have been discharged, and how much remains active. The founder coordinates automatic checkpoints. Received chat, settled task families, allocations, and eligible superseded revisions share a window of 300 historical events. Unresolved work, linked objects, current repository tips and live seed authorizations can increase the active count. An offline or withholding member delays compaction. An early discharge requires explicit approval from every member. A checkpoint rolls settled points into opening balances and commits to the previous checkpoint and retired history. A joining member verifies the roster’s certificate and current objects. Sealed peers advertise their retained generation and compare page hashes before exchanging data.

**Keep a private cache** saves subsequently discharged bodies and votes on that member’s machine. **Save a private copy** exports this local cache and current state with a SHA-256 checksum in its filename. These local caches are also carried by identity backups. Private data already disclosed to a relay running an earlier release cannot be recalled.

Browse a sprout’s **Object tree** to create nested tasks, types and typed terms. Use **Add named reference** to mount the same immutable object under several parents. Signing clients check for cycles. A proof submission can select local references as Lean variables. Their signed target IDs and the exact bindings used travel with the submission. A task used as a binding denotes its goal type, a proof denotes its checked term, and a typed term denotes its value.

The executable includes libhydrogen’s portable C implementation (upstream revision `05d569efd91bde52f722f29b5937df99c75d22bc`, ISC license in `crypto/vendor/LICENSE`). Each server starts a fresh transport keypair. Its existing Ed25519 identity authenticates the key in a nonce-bound mesh response. Replica bodies use libhydrogen Noise N key exchange and authenticated secret boxes. Members running incompatible releases must upgrade to exchange replicas. Source builds need a C compiler, and the resulting platform-specific Beans binary contains the crypto code.

## Offline delivery through a mailbox relay

A node running `lake exe beans serve` advertises `mailbox-v1`. The sender and recipient each add the same relay with `lake exe beans seed RELAY_ID RELAY_URL`. Use a loopback URL for a local demo or an HTTPS origin for a remote mailbox. Run the following commands in the indicated user's project, replacing the capitalized values.

| Who | Command | Result |
| --- | --- | --- |
| Recipient | `lake exe beans mail register RELAY_ID` | Publishes a signed encryption address on that relay for 30 days. Repeat to renew. The recipient can now go offline. |
| Sender | `lake exe beans mail send RELAY_ID RECIPIENT_ID note.md` | Encrypts the file for the recipient and creates a pending delivery. Save the returned ID. |
| Recipient, later | `lake exe beans mail receive RELAY_ID` | Retrieves waiting deliveries, verifies the offers, checks decryption, commits the bytes to the local inbox and signs a receipt for each. |
| Sender | `lake exe beans mail status RELAY_ID DELIVERY_ID` | Reports pending or verifies and returns the recipient's signed receipt. |
| Recipient | `lake exe beans mail inbox` | Lists local delivery IDs. |
| Recipient | `lake exe beans mail save DELIVERY_ID note.md` | Decrypts the local copy into a new file. |

Each offer binds the sender, relay, recipient, ciphertext digest, expiry and a random nonce. Its canonical body hash identifies the delivery obligation. The relay signs acceptance of that ID through the offer’s expiry. Fetching a message leaves it open. A receipt signed by the named recipient for that ID, relay and digest closes it. The relay atomically removes the payload and records the signed offer and receipt for seven days. An unclaimed offer expires within seven days. Retrying the same signed offer or receipt is idempotent during its retention period. A fresh `mail send` creates a new delivery.

The relay sees both identities, timing and ciphertext size. The packaged client encrypts the file before sending. Mail never invokes a handler or joins a sprout. The recipient's regular identity export includes its mailbox decryption key and local inbox. Back up the relay's project database to preserve its pending deliveries and receipt log across machine replacement. The relay accepts ciphertexts up to 128 KiB, with 1,024 pending deliveries, 32 MiB of pending payloads and 8,192 combined pending and logged entries per database.

## Event API

Clients send a versioned JSON event to `POST /node/events`, for example `{"v":1,"type":"inventory.get","data":{}}`. The HTTP response contains the result or an error with a non-success status. Workspace actions use `ui.<operation>` and require a workspace-enabled node, loopback access and the matching browser origin. The peer-only endpoint `/node/peer-events` always uses network-peer permissions. Existing HTTP routes translate older clients' requests into events.

Peer events include `inventory.get`, `object.get`, `mesh.announce`, `mesh.find`, `mesh.self`, `relay.forward`, `proof.submit` and `proof.invoke`. The proof operations retain their explicit server opt-in. Live searches and reads use request/reply. Durable deliveries use `mail.register`, `mail.address`, `mail.offer`, `mail.list`, `mail.get`, `mail.receipt` and `mail.status`. A delivery receipt establishes an acknowledgment by the recipient. Bounty acceptance and payment have their own completion rules.

For native stream clients, `lake exe beans serve --event-port 7332` adds a TCP listener on the same bind address. Each frame starts with a four-byte unsigned big-endian byte count followed by UTF-8 JSON. Requests carry one event each, with a 6 MiB input limit. Each reply is wrapped in `{"ok":...}` or `{"error":...}`. This listener uses plain TCP and peer permissions.

Browser integrations can import `beansChannel` from `/event-channel.js` in the local workspace. Pass an **already open** WebSocket or reliable ordered RTCDataChannel and call `await beansChannel(channel).request("inventory.get", {})`. The serving end can call `beansChannel(channel, {serve:true})` to forward inbound events to its local peer-only endpoint. These channels carry one JSON text message per frame, subject to the transport's message-size limit. The application supplies the WebSocket connection or WebRTC signaling and ICE negotiation.

## Bootstrap deployment

The production VM checks the private repository’s `main` branch about once every five minutes using a read-only deploy key. When the tip changes, a dedicated system account checks out that exact revision, builds Beans and runs the mailbox and relay integration tests in disposable workspaces. After the tests pass, the updater checks that the commit is still the tip of `main`, atomically installs the tested executable and restarts `beans.service`. It verifies the inventory against the pinned node fingerprint and restores the previous binary if startup or the identity check fails. Deployments preserve the production workspace and database and run independently of GitHub Actions.

On the VM, `sudo cat /var/lib/beans-deployment/revision` shows the commit that passed the production check. Use `journalctl -u beans-deploy.service` for deployment logs. To roll back a release intentionally, revert it on `main` and push. Changes to the privileged updater scripts themselves require an administrator to reinstall them.

For a replacement VM, copy the three updater scripts under `deploy/gcp` to one directory. Run `sudo bash install-updater.sh KNOWN_HOSTS NODE_FINGERPRINT` there, using GitHub's published Ed25519 host key with the host field `[ssh.github.com]:443`. Register the printed public key as a **read-only deploy key** on the private source repository, then run `sudo systemctl enable --now beans-deploy.timer`.
