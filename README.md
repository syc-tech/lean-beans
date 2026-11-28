# Lean Beans

Lean Beans is a peer-to-peer workspace for groups to share Lean proofs, notes, and files. [Documentation](https://leanbeans.dev/)

## Install

For an existing Lean project (tested with Lean 4.36.0), add Beans to `lakefile.toml`:

```toml
[[require]]
name = "lean-beans"
git = "https://github.com/syc-tech/lean-beans.git"
rev = "main"
```

For `lakefile.lean`, use `require «lean-beans» from git "https://github.com/syc-tech/lean-beans.git" @ "main"`. From the project root, run:

```sh
lake update lean-beans
lake exe lean-beans/beans --web
```

Lake fetches Beans into `.lake/packages/lean-beans/` and pins the revision in `lake-manifest.json`. Beans keeps new account and sprout state in the Git-ignored `.leanbeans/`; existing projects keep their `.beans/` database. Use Python 3.9+, Git, OpenSSH 8.2+, a C compiler, and GitHub access to this private repository. [Install Lean and Lake](https://lean-lang.org/install/)

**Apple silicon (macOS 15+).** Install the Xcode Command Line Tools (`xcode-select --install`), unzip the prebuilt installer, then double-click **Install Beans.command**. [Download the macOS binary ZIP](https://github.com/syc-tech/lean-beans/releases/download/v0.1.0/lean-beans-macos-arm64.zip)

**Install with Lake (macOS or Linux).** Install a C compiler, Cargo and the [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/). Then install the desktop launcher from your existing project:

```sh
lake exe lean-beans/beans install-desktop
```

## Run

Open **Beans** from `~/Applications` on macOS or the applications menu on Linux. To use your existing project’s accounts, run `lake exe lean-beans/beans` (terminal) or `lake exe lean-beans/beans --web` (browser) from its root.

For a separate Git checkout of a joined sprout, run these commands from the host project, substituting its sprout ID and your account ID. The destination can be a sibling directory:

```sh
lake build lean-beans/git-remote-bean
BEANS_PROJECT="$PWD" lake env git clone "bean://SPROUT_ID/ACCOUNT_ID" ../my-sprout
BEANS_PROJECT="$PWD" lake env git -C ../my-sprout fetch
```
