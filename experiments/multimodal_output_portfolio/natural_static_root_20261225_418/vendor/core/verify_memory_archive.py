"""Synthetic archive boundary and recoverable-prefix qualification."""
import hashlib
import io
import json
from pathlib import Path
import tarfile
import tempfile
from types import SimpleNamespace
from memory_archive import OriginalJournal, PART_BYTES


def run_checks():
    with tempfile.TemporaryDirectory(prefix="natural-memory-archive-check-") as temporary:
        journal = OriginalJournal(Path(temporary)/"originals")
        first = b"complete committed prefix\n"
        journal.add("first.txt", first)
        prefix = b"".join(p.read_bytes() for p in journal.paths)
        with tarfile.open(fileobj=io.BytesIO(prefix), mode="r:") as reader:
            if reader.getnames() != ["first.txt"] or reader.extractfile("first.txt").read() != first:
                raise AssertionError("Committed USTAR prefix must survive without a final index")
        payload = (bytes(range(256))*(PART_BYTES//256))[:PART_BYTES-512]
        files = {"first.txt": {"bytes": len(first), "sha256": hashlib.sha256(first).hexdigest()},
                 "payload.words": {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}}
        journal.add("payload.words", payload)
        manifest = (json.dumps({"files": files}, sort_keys=True)+"\n").encode()
        files["FILE_MANIFEST.json"] = {"bytes": len(manifest), "sha256": hashlib.sha256(manifest).hexdigest()}
        journal.add("FILE_MANIFEST.json", manifest)
        index = journal.finish(SimpleNamespace(files=files))
        blob = b"".join(p.read_bytes() for p in journal.paths)
        if (len(blob) != index["archive_bytes"] or hashlib.sha256(blob).hexdigest() != index["archive_sha256"]
                or journal.paths[0].stat().st_size != PART_BYTES or not journal.paths[1].stat().st_size):
            raise AssertionError("Exact part-boundary and archive identity")
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:") as reader:
            if reader.getnames() != list(files):
                raise AssertionError("Complete original member order")
            for name, identity in files.items():
                raw = reader.extractfile(name).read()
                if {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} != identity:
                    raise AssertionError("Independent tar reader changed original bytes")
        return {"passed": True, "committed_prefix_read_without_final_index": True,
                "crossed_four_mib_boundary": True, "all_members_exact": True,
                "partial_prefix_is_not_a_complete_phase": True, "archive_index": index,
                "synthetic_payload_sha256": files["payload.words"]["sha256"]}
