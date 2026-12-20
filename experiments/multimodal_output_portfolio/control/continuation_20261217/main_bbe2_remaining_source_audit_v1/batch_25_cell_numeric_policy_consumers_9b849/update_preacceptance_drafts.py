"""Guarded replacement of this batch's unfrozen metadata drafts only."""
import hashlib
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
allowed = {"PRIOR_FORMAL_ROOT_REVIEW.actual.json", "LIVE_DD25_FORMAL_ROOT_REVIEW.actual.json", "PRIOR_COVERAGE_STATUS.json", "SOURCE_IDENTITIES.json", "PREPARATION_HISTORY.json", "SCOPE_ZH.md", "REPORT_ZH.md", "finalize_metadata.py", "METADATA_EXECUTION.json"}
updates = json.loads(sys.argv[1])
prepared = []
for name, change in updates.items():
    if name not in allowed or Path(name).name != name:
        raise ValueError("outside own draft metadata")
    before = (root / name).read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(before)).encode() + b"\0" + before).hexdigest()
    after = change["new_content"].encode("utf-8")
    if actual != change["old_git_blob"] and before != after:
        raise ValueError("unexpected preimage")
    prepared.append((name, before, after))
result = []
for name, before, after in prepared:
    if (root / name).read_bytes() != before:
        raise ValueError("metadata changed")
    if before != after:
        (root / name).write_bytes(after)
    result.append({"file": name, "bytes": len(after), "sha256": hashlib.sha256(after).hexdigest(), "git_blob": hashlib.sha1(b"blob " + str(len(after)).encode() + b"\0" + after).hexdigest(), "updated": before != after})
print(json.dumps({"metadata_only": True, "files": result}, ensure_ascii=False))
