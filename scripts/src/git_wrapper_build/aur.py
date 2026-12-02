"""Arch package: run ``makepkg`` on ``packaging/arch/PKGBUILD``.

The PKGBUILD clones the pushed ``main`` from GitHub, so only pushed code is
packaged. ``SRCDEST``/``BUILDDIR``/``PKGDEST`` are redirected so makepkg's bare
clone and build tree never land in ``packaging/arch/``. Nothing is installed:
the finished ``.pkg.tar.zst`` is left for ``pacman -U``.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Mapping
from pathlib import Path

from . import paths, ui
from .errors import BuildError, UsageError
from .process import run

PKGBUILD_DIR = Path("packaging") / "arch"


def work_dir(root: Path) -> Path:
    """Scratch space for makepkg's clone and build tree."""
    return root / "build" / "packaging"


def build_pkg(
    root: Path,
    *,
    env: Mapping[str, str] | None = None,
    dry_run: bool = False,
    clean: bool = False,
) -> list[Path]:
    """Build the package; return the produced ``.pkg.tar.*`` files."""
    pkg_dir = root / PKGBUILD_DIR
    dist = paths.dist_dir(root)
    work = work_dir(root)

    if not (pkg_dir / "PKGBUILD").is_file():
        raise UsageError(f"no PKGBUILD at {paths.display(root, pkg_dir / 'PKGBUILD')}")
    if not dry_run and shutil.which("makepkg") is None:
        raise UsageError("makepkg not found: this command needs an Arch-based system")

    if clean:
        ui.step("Cleaning previous package output...")
        if not dry_run:
            shutil.rmtree(work, ignore_errors=True)
            for old in dist.glob("*.pkg.tar.*"):
                old.unlink()

    full_env = dict(os.environ if env is None else env)
    full_env["SRCDEST"] = str(work / "src")
    full_env["BUILDDIR"] = str(work / "build")
    full_env["PKGDEST"] = str(dist)
    if not dry_run:
        for directory in (work / "src", work / "build", dist):
            directory.mkdir(parents=True, exist_ok=True)

    ui.step("Building Arch package (makepkg)...")
    result = run(["makepkg", "-f"], env=full_env, cwd=str(pkg_dir), dry_run=dry_run)
    if result.returncode != 0:
        raise BuildError(f"makepkg failed (exit {result.returncode})")
    if dry_run:
        return []

    built = sorted(dist.glob("*.pkg.tar.*"))
    if not built:
        raise BuildError(f"makepkg produced no package in {paths.display(root, dist)}")
    ui.ok(f"\nPackage(s) in {paths.display(root, dist)}:")
    for pkg in built:
        ui.note(f"  {paths.display(root, pkg)}")
    ui.note("\nInstall with:  sudo pacman -U " + " ".join(str(p) for p in built))
    return built
