"""``aur``: makepkg is faked, so no Arch system is needed."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from git_wrapper_build import aur
from git_wrapper_build.errors import BuildError, UsageError


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / "packaging" / "arch").mkdir(parents=True)
    (tmp_path / "packaging" / "arch" / "PKGBUILD").write_text("pkgname=x\n")
    return tmp_path


def fake_makepkg(tmp_path: Path, monkeypatch, *, produce: bool = True) -> Path:
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "makepkg.log"
    script = bindir / "makepkg"
    body = f'echo "$PWD|$SRCDEST|$BUILDDIR|$PKGDEST|$@" > {log}\n'
    if produce:
        body += 'touch "$PKGDEST/git_wrapper-1-1-x86_64.pkg.tar.zst"\n'
    script.write_text("#!/bin/sh\n" + body)
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    return log


def test_runs_makepkg_in_the_pkgbuild_dir_with_redirected_dirs(root: Path, monkeypatch):
    log = fake_makepkg(root, monkeypatch)
    built = aur.build_pkg(root)
    cwd, src, build, dest, args = log.read_text().strip().split("|")
    assert Path(cwd) == (root / "packaging" / "arch").resolve()
    assert Path(src) == root / "build" / "packaging" / "src"
    assert Path(build) == root / "build" / "packaging" / "build"
    assert Path(dest) == root / "dist" / "linux"
    assert args == "-f"
    assert [p.name for p in built] == ["git_wrapper-1-1-x86_64.pkg.tar.zst"]


def test_missing_makepkg_is_a_usage_error(root: Path, monkeypatch):
    monkeypatch.setenv("PATH", str(root))
    with pytest.raises(UsageError, match="makepkg"):
        aur.build_pkg(root)


def test_missing_pkgbuild_is_a_usage_error(tmp_path: Path):
    with pytest.raises(UsageError, match="PKGBUILD"):
        aur.build_pkg(tmp_path)


def test_no_package_produced_is_an_error(root: Path, monkeypatch):
    fake_makepkg(root, monkeypatch, produce=False)
    with pytest.raises(BuildError, match="no package"):
        aur.build_pkg(root)


def test_dry_run_runs_nothing(root: Path, monkeypatch):
    log = fake_makepkg(root, monkeypatch)
    assert aur.build_pkg(root, dry_run=True) == []
    assert not log.exists()


def test_clean_removes_old_output(root: Path, monkeypatch):
    fake_makepkg(root, monkeypatch)
    dist = root / "dist" / "linux"
    dist.mkdir(parents=True)
    (dist / "old-0-1-x86_64.pkg.tar.zst").touch()
    built = aur.build_pkg(root, clean=True)
    assert [p.name for p in built] == ["git_wrapper-1-1-x86_64.pkg.tar.zst"]
