# Lean Beans

Lean Beans is a peer-to-peer workspace for groups to share Lean proofs, notes, and files. [Documentation](https://leanbeans.dev/)

## Install

Both options require Lean and Lake, Python 3.9+, Git and OpenSSH 8.2+. Sign in to GitHub with access to this private repository. [Install Lean and Lake](https://lean-lang.org/install/)

**Apple silicon (macOS 15+).** Install the Xcode Command Line Tools (`xcode-select --install`), unzip the prebuilt installer, then double-click **Install Beans.command**. [Download the macOS binary ZIP](https://github.com/syc-tech/lean-beans/releases/download/v0.1.0/lean-beans-macos-arm64.zip)

**Install with Lake (macOS or Linux).** Install a C compiler, Cargo and the [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/). Then clone the release and run the installer:

```sh
git clone --branch v0.1.0 --depth 1 https://github.com/syc-tech/lean-beans.git
cd lean-beans
lake exe beans install-desktop
```

## Run

Open **Beans** from `~/Applications` on macOS or the applications menu on Linux. For the terminal or browser client, run `lake exe beans` or `lake exe beans --web` from the source folder.
