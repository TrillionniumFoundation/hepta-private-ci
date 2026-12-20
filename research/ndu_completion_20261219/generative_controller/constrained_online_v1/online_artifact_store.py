"""Independent online archive contract; the frozen 96-actor store stays unchanged."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import tarfile

PART_BYTES = 4*1024*1024
MAX_RECORD_PARTS = 8
MAX_DECODED_BYTES = 512*1024*1024
ARCHIVE_BYTES = 16*1024*1024
ARCHIVE_NAMES = tuple(f"ORIGINAL_ARTIFACTS_{index:03d}.tar.gz" for index in range(8))
METADATA_NAMES = ("INPUTS.json", "PLAN.json", "dependencies.log", "MODEL_MANIFEST.json", "OUTPUTS.json",
                  "RUN_MANIFEST.json", "PREDICTIONS_FIXED_BEFORE_SCORING.json", "TOKEN_BYTES.json",
                  "TOKENIZER_ADMISSION.json", "PROCESSOR_PREFLIGHT.json", "DECODER_SOURCE_MANIFEST.json", "ONLINE_GATE.json",
                  "CRITICS_FIXED_BEFORE_TEST_SCORING.json", "DECISIONS.json", "POLICY_RUNS.json")
TOKENIZER_NAMES = ("TOKENIZER_ORIGINAL.json", "TOKENIZER_CONFIG_ORIGINAL.json")


def file_identity(path):
    digest, count = hashlib.sha256(), 0
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024*1024), b""):
            digest.update(block)
            count += len(block)
    return {"name": path.name, "bytes": count, "sha256": digest.hexdigest()}


def atomic_json(path, value):
    temporary = path.with_name(path.name+".partial")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, sort_keys=True, separators=(",", ":"), allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def tar_cost(size):
    return 512+((size+511)//512)*512


class _RecordParts:
    def __init__(self, store, ordinal):
        self.store, self.ordinal = store, ordinal
        self.handle, self.current_size, self.total = None, 0, 0
        self.names, self.digest = [], hashlib.sha256()

    def write(self, data):
        view, accepted = memoryview(data), len(data)
        while view:
            if self.handle is None:
                if len(self.names) == self.store.maximum_parts:
                    raise ValueError("compressed record exceeds declared part capacity; no complete record retained")
                name = f"RECORD_{self.ordinal:03d}.json.gz.part{len(self.names):03d}"
                self.handle = (self.store.root/name).open("xb")
                self.names.append(name)
                self.store.record_names.append(name)
                self.current_size = 0
            take = min(len(view), self.store.part_bytes-self.current_size)
            block, view = view[:take], view[take:]
            self.handle.write(block)
            self.digest.update(block)
            self.current_size += take
            self.total += take
            if self.current_size == self.store.part_bytes:
                self.close_current()
        return accepted

    def close_current(self):
        if self.handle is not None:
            self.handle.flush()
            os.fsync(self.handle.fileno())
            self.handle.close()
            self.handle = None

    def flush(self):
        if self.handle is not None:
            self.handle.flush()


class ArtifactStore:
    """Retain complete records or explicit partial bytes, never trimmed score support."""

    def __init__(self, root, *, part_bytes=PART_BYTES, maximum_parts=MAX_RECORD_PARTS,
                 decoded_limit=MAX_DECODED_BYTES, archive_bytes=ARCHIVE_BYTES):
        self.root = Path(root)
        self.part_bytes, self.maximum_parts = part_bytes, maximum_parts
        self.decoded_limit, self.archive_bytes = decoded_limit, archive_bytes
        self.record_names, self._archive_identities = [], {}
        if min(part_bytes, maximum_parts, decoded_limit, archive_bytes) <= 0:
            raise ValueError("artifact capacities must be positive")

    def _record_groups(self, reserved=()):
        groups, sizes = [[]], [10240]
        entries = [(name, (self.root/name).stat().st_size) for name in self.record_names]
        entries.extend((None, size) for size in reserved)
        for name, size in entries:
            cost = tar_cost(size)
            if cost+10240 > self.archive_bytes:
                raise ValueError("a record part cannot fit its declared archive")
            if sizes[-1]+cost > self.archive_bytes:
                groups.append([])
                sizes.append(10240)
            groups[-1].append(name)
            sizes[-1] += cost
        if len(groups) > len(ARCHIVE_NAMES)-2:
            raise ValueError("fixed record archive capacity is exhausted before another dispatch")
        return groups+[[] for _ in range(len(ARCHIVE_NAMES)-2-len(groups))]

    def ensure_next_record_capacity(self):
        """Reserve the maximum next record before its physical dispatch."""
        self._record_groups([self.part_bytes]*self.maximum_parts)

    def write_record(self, ordinal, row):
        if type(ordinal) is not int or not 0 <= ordinal < 192:
            raise ValueError("record ordinal is outside the predeclared actor")
        if type(row["slot"]) is not int or not 0 <= row["slot"] < 96 or row["action"] not in ("initial", "refine"):
            raise ValueError("record slot/action is outside the predeclared actor")
        if row["packet_index"] != 64+row["slot"]//3 or row["experimental_split"] != "sealed_test":
            raise ValueError("record packet/split differs from the scheduled slot")
        if row["record_ordinal"] != ordinal or ordinal != 2*row["slot"]+int(row["action"] == "refine"):
            raise ValueError("record identity differs from policy slot/action")
        parts = _RecordParts(self, ordinal)
        decoded_digest, decoded_bytes = hashlib.sha256(), 0
        encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), allow_nan=False)
        try:
            with gzip.GzipFile(fileobj=parts, mode="wb", mtime=0) as compressed:
                for text in encoder.iterencode(row):
                    block = text.encode("utf-8")
                    decoded_bytes += len(block)
                    if decoded_bytes > self.decoded_limit:
                        raise ValueError("record exceeds declared decoded-byte capacity")
                    decoded_digest.update(block)
                    compressed.write(block)
        finally:
            parts.close_current()
        artifact = {"schema": "hepta.ndu.gzip-json-record-parts.v1", "compression": "gzip",
                    "decoded_bytes": decoded_bytes, "decoded_sha256": decoded_digest.hexdigest(),
                    "compressed_bytes": parts.total, "compressed_sha256": parts.digest.hexdigest(),
                    "parts": [file_identity(self.root/name) for name in parts.names]}
        return {"record_ordinal": ordinal, "slot": row["slot"], "policy": row["policy"],
                "packet_index": row["packet_index"], "experimental_split": row["experimental_split"],
                "action": row["action"], "record_artifact": artifact}

    def refresh_archives(self):
        """Checkpoint fixed artifacts after metadata changes and every retained call."""
        originals = (*METADATA_NAMES, *TOKENIZER_NAMES, *self.record_names)
        files = [file_identity(self.root/name) for name in originals]
        manifest_path = self.root/"ORIGINAL_ARTIFACT_MANIFEST.json"
        atomic_json(manifest_path, {"schema": "hepta.ndu.original-artifacts.v1", "files": files,
                                  "record_parts_may_include_explicit_failed_attempt_bytes": True})
        file_map = {row["name"]: row for row in files}
        file_map[manifest_path.name] = file_identity(manifest_path)
        metadata_names = [name for name in METADATA_NAMES if name != "TOKEN_BYTES.json"]
        tokenizer_names = [*TOKENIZER_NAMES, "TOKEN_BYTES.json"]
        if 10240+sum(tar_cost(file_map[name]["bytes"]) for name in tokenizer_names) > self.archive_bytes:
            metadata_names.append(tokenizer_names.pop())
        groups = [metadata_names+[manifest_path.name], tokenizer_names, *self._record_groups()]
        archive_records = []
        for archive_name, names in zip(ARCHIVE_NAMES, groups):
            members = [file_map[name] for name in names]
            if 10240+sum(tar_cost(row["bytes"]) for row in members) > self.archive_bytes:
                raise ValueError("original metadata exceeds declared archive capacity")
            identity = json.dumps(members, sort_keys=True)
            if self._archive_identities.get(archive_name) != identity:
                path = self.root/archive_name
                temporary = path.with_name(path.name+".partial")
                with tarfile.open(temporary, "w:gz", format=tarfile.GNU_FORMAT) as archive:
                    for name in names:
                        archive.add(self.root/name, arcname=name, recursive=False)
                with temporary.open("rb") as handle:
                    os.fsync(handle.fileno())
                os.replace(temporary, path)
                self._archive_identities[archive_name] = identity
            archive_records.append(dict(file_identity(self.root/archive_name), members=names))
        result = {"schema": "hepta.ndu.fixed-artifact-archives.v1", "archives": archive_records,
                  "original_manifest": file_identity(manifest_path),
                  "empty_archives_are_intentional": True, "model_cache_included": False}
        atomic_json(self.root/"ARCHIVE_MANIFEST.json", result)
        return result
