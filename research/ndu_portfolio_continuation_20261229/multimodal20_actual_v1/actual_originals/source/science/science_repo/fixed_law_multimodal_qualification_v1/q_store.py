"""Finite whitelist and inclusive retained capacity around unchanged IO primitives."""
import hashlib
import json
from pathlib import Path
import stat
from .actions_io import bounded_read, exact_path, put, raw_json
from .q_contract import allowed, FILE_CAP, TOTAL_CAP, FILE_COUNT, JSON_WRITER_CAP


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=False)

    def scan(self):
        records, total, entries = [], 0, 0
        for path in sorted(self.root.rglob("*")):
            entries += 1
            if entries > FILE_COUNT + 64:
                raise ValueError("OUTPUT_ENTRY_CAP")
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise ValueError("OUTPUT_SPECIAL_FILE")
            if not stat.S_ISREG(mode):
                continue
            name = path.relative_to(self.root).as_posix()
            if not allowed(name):
                raise ValueError("OUTPUT_NAME")
            raw = bounded_read(path, FILE_CAP)
            total += len(raw)
            records.append(dict(path=name, bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest()))
            if len(records) > FILE_COUNT or total > TOTAL_CAP:
                raise ValueError("OUTPUT_CAPACITY")
        return records, total

    def write(self, name, value):
        if not allowed(name):
            raise ValueError("OUTPUT_NAME")
        raw = raw_json(value)
        if len(raw) > JSON_WRITER_CAP:
            raise ValueError("JSON_WRITER_CAP")
        records, total = self.scan()
        if (any(r["path"] == name for r in records) or len(records) + 1 > FILE_COUNT
                or total + len(raw) > TOTAL_CAP):
            raise ValueError("OUTPUT_CREATE_OR_CAP")
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        result = put(self.root, name, value)
        observed = bounded_read(exact_path(self.root, name), FILE_CAP)
        if observed != raw:
            raise ValueError("OUTPUT_EXACT_READBACK")
        return result

    def read(self, name):
        raw = bounded_read(exact_path(self.root, name), FILE_CAP)
        value = json.loads(raw, parse_constant=lambda s: (_ for _ in ()).throw(
            ValueError("JSON_NONFINITE")))
        if raw_json(value) != raw:
            raise ValueError("NONCANONICAL_JSON")
        return value

    def identity(self, name):
        raw = bounded_read(exact_path(self.root, name), FILE_CAP)
        return dict(path=name, bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

    def seal(self, phase, rows, value):
        expected = sorted(rows, key=lambda r: r["path"])
        for row in expected:
            if self.identity(row["path"]) != row:
                raise ValueError("PRESEAL_IDENTITY")
        return self.write("CANDIDATE_SEAL.json", dict(
            schema="multimodal-m9.candidate-seal.v1", phase=phase,
            files=expected, details=value, candidate_count=20,
            reference_imported=False, immutable_after_seal=True))

    def verify_seal(self, expected_identity):
        if self.identity("CANDIDATE_SEAL.json") != expected_identity:
            raise ValueError("SEAL_IDENTITY")
        seal = self.read("CANDIDATE_SEAL.json")
        for row in seal["files"]:
            if self.identity(row["path"]) != row:
                raise ValueError("SEALED_MEMBER_CHANGED")
        return seal

    def manifest(self, passed_before_final_exit, clock):
        rows, total = self.scan()
        result = dict(schema="multimodal-m9.qualification-artifacts.v1",
            files_excluding_self=rows, bytes_including_self=0,
            files_including_self=len(rows) + 1,
            passed_before_final_exit=passed_before_final_exit,
            final_exit_zero_and_outer_readback_required=True, clock=clock.record())
        for _ in range(12):
            n = total + len(raw_json(result))
            if n == result["bytes_including_self"]:
                break
            result["bytes_including_self"] = n
        else:
            raise ValueError("MANIFEST_SIZE_FIXPOINT")
        if n > TOTAL_CAP or len(rows) + 1 > FILE_COUNT:
            raise ValueError("MANIFEST_INCLUSIVE_CAP")
        return self.write("ARTIFACT_MANIFEST.json", result)
