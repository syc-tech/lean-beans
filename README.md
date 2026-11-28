# Lean Beans

Lean Beans is a peer-to-peer workspace for groups to share Lean proofs, notes, and files. [Documentation](https://leanbeans.dev/)

## Install from an existing Lean project

On macOS or Linux, start with Lean and Lake, Python 3.9+, Git, OpenSSH 8.2+ and a C compiler. Building the desktop app also requires Cargo and the [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/).

With GitHub access to this private repository, add Beans to your project’s `lakefile.toml`:

```toml
[[require]]
name = "lean-beans"
git = "https://github.com/syc-tech/lean-beans.git"
rev = "main"
```

For `lakefile.lean`, use `require «lean-beans» from git "https://github.com/syc-tech/lean-beans.git" @ "main"`. From the project root, run:

```sh
lake --keep-toolchain update lean-beans
lake exe lean-beans/beans install-desktop
```

Lake keeps the dependency in `.lake/packages/lean-beans/` and pins its revision in `lake-manifest.json`.

**Prebuilt option for Apple silicon (macOS 15+).** With Lean, Lake, Python, Git, OpenSSH and the Xcode Command Line Tools installed, unzip the archive and double-click **Install Beans.command**. [Download the macOS installer](https://github.com/syc-tech/lean-beans/releases/download/v0.1.0/lean-beans-macos-arm64.zip)

## Run

- **Desktop workspace** (`~/.leanbeans`) — Open **Beans** from `~/Applications` on macOS or the applications menu on Linux.
- **Project workspace** — From the project root, run `lake exe lean-beans/beans --gui`. Use `--web` for the browser or omit the flag for the terminal. Project accounts and sprouts live in the Git-ignored `.leanbeans/` directory. Older projects keep their existing `.beans/` database.

For a separate Git checkout of a joined sprout, run these commands from the host project, substituting its sprout ID and your account ID. The destination can be a sibling directory:

```sh
lake build lean-beans/git-remote-bean
BEANS_PROJECT="$PWD" lake env git clone "bean://SPROUT_ID/ACCOUNT_ID" ../my-sprout
BEANS_PROJECT="$PWD" lake env git -C ../my-sprout fetch
```
