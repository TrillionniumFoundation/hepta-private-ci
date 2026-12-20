"""Read-only metadata validation; repository sources are data, never imported."""
import hashlib
import json
from pathlib import Path
root = Path(__file__).resolve().parent
identities = json.loads((root/"SOURCE_IDENTITIES.json").read_bytes())
ledger = json.loads((root/"READ_LEDGER.json").read_bytes())
checks = 0
def need(ok, message):
    global checks
    checks += 1
    if not ok:
        raise ValueError(message)
need(identities["file_count"] == len(identities["files"]) == 11, "eleven originals")
need(ledger["complete_visible_segments"] == len(ledger["segments"]) == 17, "seventeen complete segments")
for f in identities["files"]:
    data = (root/"sources"/f["path"]).read_bytes()
    blob = hashlib.sha1(b"blob "+str(len(data)).encode("ascii")+b"\0"+data).hexdigest()
    lines = data.decode("utf-8").splitlines()
    need(blob == f["git_blob"] and len(data) == f["bytes"] and hashlib.sha256(data).hexdigest() == f["sha256"], "source identity "+f["path"])
    need(len(lines) == f["lines"] and f["semantic_read_complete"] and f["normal_full_git_fetch"], "source complete "+f["path"])
    need(f["global_coverage_added"] == 0 and f["source_at_fixed9b849"], "no repeated global credit")
    pos = 1
    own = sorted((r for r in ledger["segments"] if r["path"] == f["path"]),key=lambda r:r["start"])
    for r in own:
        need(r["start"] == pos and pos <= r["end"] <= len(lines) and r["display_complete"], "contiguous visible range")
        piece = ("\n".join(lines[r["start"]-1:r["end"]])+"\n").encode("utf-8")
        need(len(piece) == r["range_bytes"] and hashlib.sha256(piece).hexdigest() == r["range_sha256"], "segment byte identity")
        need(r["git_blob"] == blob and r["new_global_coverage_credit"] == 0, "segment version and scope")
        pos = r["end"] + 1
    need(pos == len(lines)+1 and [r["id"] for r in own] == f["full_read_segment_ids"], "full file range")
need(sum(f["bytes"] for f in identities["files"]) == 99038 and sum(f["lines"] for f in identities["files"]) == 2652, "totals")
print(json.dumps({"status":"PASS","checks":checks,"source_ref":identities["source_ref"],"source_files":11,"source_bytes":99038,"source_lines":2652,"complete_visible_segments":17,"global_coverage_added":0,"project_source_executed":False,"project_tests_executed":False,"H_or_native_called":False,"refs_changed":False}))
