"""Let the AppImage's Qt Multimedia start without libva (packaging/appimage/build.sh).

PySide6 6.12.1's libQt6Multimedia links libva and libva-drm itself. The AppImage doesn't carry them (the build
machine's need a newer C library than the wheels'), and not every system has them, so on those it couldn't load
at all: no sound. Qt ships stand-ins beside it (libQt6FFmpegStub-va*.so.2) that load the real libva when it's
there and do without it when it isn't; FFmpeg's own libraries already use them. This points every library that
names a real libva at its stand-in, then checks none is left.

    python packaging/appimage/unlink_libva.py <AppDir> <patchelf>
"""
import subprocess
import sys
from pathlib import Path

STANDINS = {"libva.so.2": "libQt6FFmpegStub-va.so.2", "libva-drm.so.2": "libQt6FFmpegStub-va-drm.so.2",
            "libva-x11.so.2": "libQt6FFmpegStub-va-x11.so.2"}


def needed(patchelf, lib):
    out = subprocess.run([patchelf, "--print-needed", str(lib)], capture_output=True, text=True)
    return out.stdout.split() if out.returncode == 0 else []


def main(appdir, patchelf):
    changed, left = [], []
    for lib in sorted(Path(appdir).rglob("*.so*")):
        if not lib.is_file() or lib.is_symlink():
            continue
        names = [n for n in needed(patchelf, lib) if n in STANDINS]
        if not names:
            continue
        missing = [n for n in names if not (lib.parent / STANDINS[n]).exists()]
        if missing:
            left.append(f"{lib}: {', '.join(missing)} (no stand-in beside it)")
            continue
        args = [a for n in names for a in ("--replace-needed", n, STANDINS[n])]
        subprocess.run([patchelf, *args, str(lib)], check=True)
        changed.append(lib.name)
    for lib in sorted(Path(appdir).rglob("*.so*")):
        if lib.is_file() and not lib.is_symlink() and any(n in STANDINS for n in needed(patchelf, lib)):
            left.append(str(lib))
    for name in changed:
        print(f"libva now loaded only where it's there: {name}")
    if left:
        print("Libraries still linking libva, which the AppImage doesn't carry:", *left, sep="\n  ", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
