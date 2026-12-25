from __future__ import annotations

import json
import os
import tempfile
import threading
from contextlib import contextmanager
from functools import wraps
from collections.abc import Iterable, Mapping
from pathlib import Path


def atomic_write_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(
        prefix=f".{path.stem}-", suffix=".tmp", dir=path.parent
    )
    try:
        with os.fdopen(handle, "wb") as output:
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def atomic_write_json(path: Path, value: object) -> None:
    payload = json.dumps(value, ensure_ascii=False, indent=2).encode("utf-8")
    atomic_write_bytes(path, payload)


def snapshot_files(paths: Iterable[Path]) -> dict[Path, bytes | None]:
    return {path: path.read_bytes() if path.exists() else None for path in paths}


def restore_files(snapshot: Mapping[Path, bytes | None]) -> None:
    for path, payload in snapshot.items():
        if payload is None:
            path.unlink(missing_ok=True)
        else:
            atomic_write_bytes(path, payload)


_local = threading.local()


@contextmanager
def data_lock(root: Path):
    """Serialize read/modify/replace across GUI and CLI, including nested project writes."""
    path = root.resolve() / "data" / ".write.lock"
    if getattr(_local, "current", None) == path:
        yield
        return
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX)
        previous = getattr(_local, "current", None)
        _local.current = path
        try:
            yield
        finally:
            _local.current = previous
            # Closing the file releases the OS lock even on process termination.


def serialized(operation):
    @wraps(operation)
    def call(self, *args, **kwargs):
        with data_lock(self.root):
            return operation(self, *args, **kwargs)

    return call
