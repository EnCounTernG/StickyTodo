# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from pathlib import Path


def runtime_ssl():
    """Keep Qt's build-time TLS probe and the frozen app on the same DLL pair."""
    if sys.platform != "win32":
        return []
    base = Path(sys.base_prefix)
    suffix = "-x64" if sys.maxsize > 2**32 else ""
    for folder in (base / "DLLs", base / "Library" / "bin", base):
        for version in ("3", "1_1"):
            pair = [folder / f"lib{name}-{version}{suffix}.dll" for name in ("ssl", "crypto")]
            if all(path.is_file() for path in pair):
                # PyInstaller launches isolated Python children for Qt plugins.
                os.environ["PATH"] = os.pathsep.join((str(folder), os.environ.get("PATH", "")))
                return [(str(path), ".") for path in pair]
    raise SystemExit("No matching OpenSSL DLL pair found in the build Python environment.")


a = Analysis(
    ['main.py'],
    pathex=['src'],
    binaries=runtime_ssl(),
    datas=[],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='StickyTodo',
    icon='docs/images/StickyTodo.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='StickyTodo',
)
