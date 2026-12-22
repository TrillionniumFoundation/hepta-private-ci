"""Filesystem-only native-test evidence capture; no Hepta/SQLite imports."""
from __future__ import annotations

from hashlib import sha256
import json
import os
from pathlib import Path
import sys

class EvidenceCapture:
    def __init__(self, destination):
        self.root = Path(destination).absolute()
        if self.root.is_symlink():
            raise ValueError("evidence root must not be a symlink")
        self.root.mkdir(parents=True, exist_ok=True)
        self.records = []
        self.write_json("capture-claim.json", {
            "schema": "hepta.sqlite-resource-state-native-capture.v1",
            "exclusive": True,
            "qualification": "capture only; unittest output records test success/failure",
        })

    def _target(self, relative):
        relative = Path(relative)
        if relative.is_absolute() or not relative.parts or any(p in ("..", ".") for p in relative.parts):
            raise ValueError("evidence path must be a confined relative file")
        parent = self.root
        for part in relative.parts[:-1]:
            parent = parent / part
            if parent.exists():
                if parent.is_symlink() or not parent.is_dir():
                    raise ValueError("evidence parent is not an owned directory")
            else:
                parent.mkdir(mode=0o700)
        return self.root / relative

    def write(self, relative, data, *, origin=None):
        if type(data) is not bytes:
            raise TypeError("evidence contents must be exact bytes")
        target = self._target(relative)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(target, flags, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        observed = target.read_bytes()
        if observed != data:
            raise RuntimeError("evidence changed during capture")
        row = {"path": Path(relative).as_posix(), "bytes": len(data),
               "sha256": sha256(data).hexdigest()}
        if origin is not None:
            row["origin"] = str(origin)
        self.records.append(row)
        return row

    def write_json(self, relative, value, *, origin=None):
        return self.write(relative, (json.dumps(value, indent=2) + "\n").encode("utf-8"), origin=origin)

    def copy_file(self, source, relative):
        source = Path(source)
        if source.is_symlink() or not source.is_file():
            raise ValueError("capture source must be an actual regular file")
        data = source.read_bytes()
        row = self.write(relative, data, origin=source)
        if source.read_bytes() != data:
            raise RuntimeError("source changed while being captured")
        return row

    def snapshot_directory(self, source, prefix):
        source = Path(source).resolve()
        if self.root.resolve() == source or source in self.root.resolve().parents:
            raise ValueError("evidence destination must be outside the temporary build directory")
        rows = []
        for path in sorted(source.rglob("*")):
            if path.is_symlink():
                raise ValueError("temporary build contains a symlink")
            if path.is_file():
                relative = Path(prefix) / path.relative_to(source)
                rows.append(self.copy_file(path, relative))
        return rows

    def loaded_hepta_sources(self):
        rows = []
        for name, module in sorted(tuple(sys.modules.items())):
            if name != "hepta" and not name.startswith("hepta."):
                continue
            filename = getattr(module, "__file__", None)
            if not filename:
                continue
            path = Path(filename)
            if path.suffix == ".pyc":
                from importlib.util import source_from_cache
                path = Path(source_from_cache(str(path)))
            if path.suffix != ".py" or not path.is_file():
                continue
            relative = "source/toolchain/" + name.replace(".", "/") + ".py"
            row = self.copy_file(path, relative)
            rows.append({"module": name, **row})
        self.write_json("source/loaded-hepta-source-index.json", rows)
        return rows

    def command_log(self, rows, *, prefix):
        self.write_json(str(Path(prefix) / "command-log.raw.json"), rows)
        for index, row in enumerate(rows):
            for stream in ("stdout", "stderr"):
                key = stream + "_hex"
                if key in row:
                    self.write(str(Path(prefix) / ("%03d.%s.bin" % (index, stream))),
                               bytes.fromhex(row[key]),
                               origin="existing command_log[" + str(index) + "]." + key)

    def manifest(self, relative, **details):
        return self.write_json(relative, {
            "schema": "hepta.sqlite-resource-state-native-capture-manifest.v1",
            "files": list(self.records),
            "manifest_excludes_itself": True,
            **details,
        })

