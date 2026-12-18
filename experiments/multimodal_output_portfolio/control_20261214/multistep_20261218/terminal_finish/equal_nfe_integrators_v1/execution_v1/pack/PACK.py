"""Preserve the completed namespace without importing scientific code."""
import hashlib
import json
from pathlib import Path
import stat
import zipfile

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-equal-nfe-63c8b045-81f0-v1")
SOURCE_FILES = {"PROTOCOL.json", "run_equal.py", "admission.py", "integrators.py", "reporting.py", "DESIGN_ZH.md"}
RESULT_FILES = {"RESULT.json", "PROGRESS.json", "MODEL_BINDING.json", "EXECUTED_LEDGER.json",
                "OUTPUTS.npz", "TRAJECTORIES.npz", "artifact-manifest.json"}
EXPECTED = {"SOURCE_BINDING.json"} | {"sources/" + name for name in SOURCE_FILES} | {"results/" + name for name in RESULT_FILES}
archive = ROOT / "ORIGINAL_RESULTS.zip"
manifest_path = ROOT / "ORIGINAL_RESULTS_MANIFEST.json"
if archive.exists() or manifest_path.exists():
    raise FileExistsError("Create-only preservation outputs required")
paths = {p.relative_to(ROOT).as_posix(): p for p in ROOT.rglob("*") if p.is_file()}
if set(paths) != EXPECTED or any(p.is_symlink() or not stat.S_ISREG(p.stat().st_mode) for p in paths.values()):
    raise ValueError("Exact completed source/result file set required")
raw = {name: p.read_bytes() for name, p in paths.items()}
if sum(map(len, raw.values())) > 67108864:
    raise ValueError("Preservation source exceeds 64 MiB")
def sha(data):
    return hashlib.sha256(data).hexdigest()
result = json.loads(raw["results/RESULT.json"])
binding = json.loads(raw["SOURCE_BINDING.json"])
if (result["complete"] is not True or result["failures"] != []
        or binding["source_commit"] != "63c8b045b4478c9899cd1198a450214af02670c4"
        or result["protocol_sha256"] != "18500275edb7958ae738df4874fad7d008f6024800cf9df88362f5407fe2a78c"):
    raise ValueError("Expected completed frozen experiment required")
inner = json.loads(raw["results/artifact-manifest.json"])
for item in inner["files"]:
    data = raw["results/" + item["path"]]
    if len(data) != item["bytes"] or sha(data) != item["sha256"]:
        raise ValueError("Inner artifact manifest differs")
with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_STORED) as container:
    for name, data in sorted(raw.items()):
        info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
        info.external_attr = 0o100644 << 16
        container.writestr(info, data)
with zipfile.ZipFile(archive) as container:
    if container.testzip() is not None or set(container.namelist()) != EXPECTED:
        raise ValueError("ZIP member set/CRC differs")
    if any(container.read(name) != data for name, data in raw.items()):
        raise ValueError("ZIP changed original bytes")
if any(paths[name].read_bytes() != data for name, data in raw.items()):
    raise ValueError("Original file changed during preservation")
packed = archive.read_bytes()
manifest = {"schema": "muni-equal-nfe-original-results-manifest-v1",
            "files": {name: {"bytes": len(data), "sha256": sha(data)} for name, data in sorted(raw.items())},
            "archive_bytes": len(packed), "archive_sha256": sha(packed),
            "archive_git_blob": hashlib.sha1(b"blob " + str(len(packed)).encode() + b"\0" + packed).hexdigest(),
            "model_or_metric_reexecution": False, "original_bytes_unchanged": True}
with manifest_path.open("x") as stream:
    json.dump(manifest, stream, indent=2)
    stream.write("\n")
quality = result.get("post_generation_quality", {})
print(json.dumps({"archive": str(archive), "manifest": str(manifest_path),
                  "manifest_data": manifest,
                  "result_summary": {k:v for k,v in result.items() if k not in ("cases", "post_generation_quality")},
                  "quality_keys": list(quality),
                  "quality": {k:v for k,v in quality.items() if k != "new_rows"}}, sort_keys=True), flush=True)
