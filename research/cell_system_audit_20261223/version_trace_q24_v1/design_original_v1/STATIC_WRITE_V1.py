import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path("/home/qian-qi/hepta-cell-fcf2-version-trace-kernel-design-20261223-v1")
payload = json.loads(sys.stdin.read())
if payload.get("root") != str(ROOT):
    raise RuntimeError("Unexpected design root")
names = {"CONTRACT_DRAFT_V1_ZH.md", "ABI_DRAFT_V1.json", "SOURCE_PINS_V1.json", "STATIC_WRITE_V1.py"}
files = payload["files"]
if set(files) != names:
    raise RuntimeError("Unexpected file set")
pins = json.loads(files["SOURCE_PINS_V1.json"])
before = {}
for row in pins["references"]:
    path = Path(row["path"])
    raw = path.read_bytes()
    if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise RuntimeError("Reference differs: " + str(path))
    before[str(path)] = raw
text = files["CONTRACT_DRAFT_V1_ZH.md"]
if len(text.splitlines()) >= 250:
    raise RuntimeError("Plan is no longer a small static contract")
ROOT.mkdir(mode=0o700, exist_ok=False)
records = []
for name in sorted(files):
    data = files[name].encode("utf-8")
    path = ROOT / name
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise RuntimeError("Write readback differs")
    records.append({
        "path": name, "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "git_blob_sha1": hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest(),
        "lines": len(data.decode("utf-8").splitlines()),
    })
for name, raw in before.items():
    if Path(name).read_bytes() != raw:
        raise RuntimeError("Reference changed during static write")
manifest = {
    "schema": "hepta.version_trace_q24.static_design_freeze.v1",
    "status": "STATIC_ABI_PLAN_ONLY",
    "root": str(ROOT), "files": records,
    "references_guarded_before_after": pins["references"],
    "application_implementation": "NOT_WRITTEN",
    "candidate_sources_imported": 0,
    "scientific_execution_counts": pins["numerical_and_scientific_execution_counts"],
    "operations": "Create-only text, JSON, byte identity and readback only.",
    "compiler_or_profile_mutations": 0, "git_mutations": 0,
}
raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
with (ROOT / "FREEZE_V1.json").open("xb") as stream:
    stream.write(raw)
    stream.flush()
    os.fsync(stream.fileno())
if (ROOT / "FREEZE_V1.json").read_bytes() != raw:
    raise RuntimeError("Freeze readback differs")
print(json.dumps({
    "status": manifest["status"], "root": str(ROOT),
    "files": records,
    "freeze": {"path": str(ROOT / "FREEZE_V1.json"), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()},
    "reference_count": len(before), "scientific_executions": 0,
}, ensure_ascii=False))
