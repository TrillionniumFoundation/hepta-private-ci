"""One immutable NPZ per record; no cumulative candidate recompression."""

import json

import numpy as np

from ..support import atomic_json, digest


class CaseStore:
    def __init__(self, directory, ledger):
        self.directory, self.ledger = directory, ledger
        self.entries = []
        self.finished = False

    def write(self, name, record, arrays):
        if self.finished or not name or any(character not in "abcdefghijklmnopqrstuvwxyz0123456789_" for character in name):
            raise ValueError("invalid or closed immutable record")
        path = self.directory / (name + ".npz")
        if path.exists() or any(item["name"] == name for item in self.entries):
            raise FileExistsError(path)
        if "record_json" in arrays:
            raise ValueError("record_json is a reserved array name")
        # Serialization happens before any file exists.  One atomic NPZ contains
        # the metadata and arrays together; there is no two-file commit window.
        with self.ledger.measure("artifact_io"):
            encoded = json.dumps(record, ensure_ascii=False, sort_keys=True, allow_nan=False)
            self.ledger.count("immutable_shard_attempts")
            temporary = path.with_suffix(".npz.tmp")
            with temporary.open("xb") as handle:
                np.savez_compressed(handle, record_json=np.asarray(encoded), **arrays)
            temporary.replace(path)
            entry = {"name": name, "file": path.name, "bytes": path.stat().st_size,
                     "sha256": digest(path), "array_keys": sorted(arrays),
                     "record_status": record.get("status"), "step": record.get("step"),
                     "exponent": record.get("exponent")}
            self.entries.append(entry)
            self.ledger.count("immutable_shards_completed")
            self.ledger.count("immutable_shard_bytes", entry["bytes"])
        return entry

    def finish(self, record):
        if self.finished or (self.directory / "summary.json").exists():
            raise FileExistsError("immutable case summary already exists")
        with self.ledger.measure("artifact_io"):
            # The summary is also the complete ordered shard manifest.  Every
            # rejected candidate can be replayed without a cumulative NPZ.
            value = {**record, "shards": list(self.entries),
                     "ledger_before_final_manifest": self.ledger.snapshot()}
            self.ledger.count("case_manifest_saves")
            atomic_json(self.directory / "summary.json", value)
            self.finished = True
        return value
