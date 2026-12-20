"""Correct one lost acknowledgement in own unfrozen audit metadata only."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
pairs = (
    ("READ_SEGMENTS.json", "READ_SEGMENTS.preack.json", "de4ec105da597e5946940be3bd73e869660a5f15"),
    ("READ_PROGRESS_050.json", "READ_PROGRESS_050.preack.json", "44a12963377c1fc64f2e34a3b27730b0b0c71765"),
)
prepared = []
for name, archive, pin in pairs:
    old = (root / name).read_bytes()
    if old != (root / archive).read_bytes():
        raise ValueError("original differs from preserved preimage")
    actual = hashlib.sha1(b"blob " + str(len(old)).encode() + b"\0" + old).hexdigest()
    if actual != pin:
        raise ValueError("unexpected preimage")
    value = json.loads(old)
    rows = value if isinstance(value, list) else value["accepted_segments"]
    targets = [r for r in rows if r["id"] == "b25r117"]
    if len(targets) != 1:
        raise ValueError("target arity")
    row = targets[0]
    if row["git_blob"] != "0bb0f5337d528167aa4af1b88fa84cabaf2b7f0d" or row["start_line"] != 481 or row["end_line"] != 616:
        raise ValueError("target source/range")
    if row["display_complete"] or row["model_read_complete"] or row["truncated"] or row["read_credit"] != 0:
        raise ValueError("unexpected old acknowledgement")
    row["display_complete"] = True
    row["model_read_complete"] = True
    row["read_credit"] = 1
    new = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    prepared.append((name, old, new))
result = []
for name, old, new in prepared:
    if (root / name).read_bytes() != old:
        raise ValueError("metadata changed before replacement")
    (root / name).write_bytes(new)
    result.append({"file": name, "bytes": len(new), "sha256": hashlib.sha256(new).hexdigest(), "git_blob": hashlib.sha1(b"blob " + str(len(new)).encode() + b"\0" + new).hexdigest()})
print(json.dumps({"metadata_only": True, "correction": "b25r117 visible acknowledgement only", "files": result}, ensure_ascii=False))
