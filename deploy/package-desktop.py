"""Build desktop installation archives from the committed source at HEAD."""
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".lake" / "dist"
INSTALLER = "Install Beans.command"


def run(*args, cwd, **kwargs):
    subprocess.run(args, cwd=cwd, check=True, **kwargs)


def main():
    system = {"Darwin": "macos", "Linux": "linux"}[platform.system()]
    arch = platform.machine().lower()
    name = f"lean-beans-{system}-{arch}"
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        source = work / "lean-beans-source.zip"
        run("git", "archive", "--format=zip", "--prefix=lean-beans-source/",
            "-o", source, "HEAD", cwd=ROOT)
        # unzip preserves the executable mode on the installation script.
        run("unzip", "-q", source, cwd=work)
        tree = work / "lean-beans-source"
        env = os.environ.copy()
        if system == "macos":
            env["MACOSX_DEPLOYMENT_TARGET"] = "15.0"
        run("lake", "build", "beans", cwd=tree, env=env)
        target = ROOT / ".lake" / "desktop-target"
        run("cargo", "build", "--locked", "--release", "--manifest-path", "desktop/Cargo.toml",
            "--target-dir", target, cwd=tree, env=env)
        archive = work / (name + ".zip")
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as package:
            for path, dest in [(tree / INSTALLER, INSTALLER), (tree / "lean-toolchain", "lean-toolchain"),
                               (tree / ".lake/build/bin/beans", "bin/beans"),
                               (target / "release/beans-window", "bin/beans-window"),
                               (tree / "crypto/vendor/LICENSE", "licenses/libhydrogen"),
                               (tree / "ui/vendor/KATEX-LICENSE", "licenses/KaTeX"),
                               (tree / "ui/vendor/MARKDOWN-IT-LICENSE", "licenses/markdown-it")]:
                package.write(path, f"{name}/{dest}")
        sums = work / "SHA256SUMS"
        sums.write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n"
                                for p in (archive, source)))
        for artifact in (archive, source, sums):
            artifact.replace(OUT / artifact.name)
            print(OUT / artifact.name)


if __name__ == "__main__":
    main()
