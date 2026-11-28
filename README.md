# Lean Beans

Lean Beans is a peer-to-peer workspace for groups to share Lean proofs, notes, and files. [Documentation](https://leanbeans.dev/)

## Install

On macOS or Linux, install [Lean and Lake](https://lean-lang.org/install/), Python 3.9+, Git, OpenSSH 8.2+, and a C compiler. Unzip the Beans source bundle, open the folder containing `lakefile.lean`, and run:

```sh
lake build
```

## Run

```sh
lake exe beans        # Terminal
lake exe beans --web  # Browser
lake exe beans serve  # Headless server
```
