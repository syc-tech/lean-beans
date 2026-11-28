# Lean Beans

Lean Beans is a peer-to-peer workspace for groups to share Lean proofs, notes, and files. [Documentation](https://leanbeans.dev/)

## Install

Install [Lean and Lake](https://lean-lang.org/install/), Python 3.9+, Git and OpenSSH 8.2+. On Apple silicon (macOS 15+), install the Xcode Command Line Tools, download and unzip the macOS installer, then double-click **Install Beans.command**. [Download installers](https://github.com/syc-tech/lean-beans/releases/latest)

From source on macOS or Linux, install a C compiler, Cargo and the [Tauri prerequisites](https://v2.tauri.app/start/prerequisites/), then run this in the Beans source folder:

```sh
lake exe beans install-desktop
```

## Run

Open **Beans** from `~/Applications` on macOS or the applications menu on Linux. For the terminal or browser client, run `lake exe beans` or `lake exe beans --web` from the source folder.
