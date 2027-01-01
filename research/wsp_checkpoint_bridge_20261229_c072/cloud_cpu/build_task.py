"""Package public WSP sources for a bounded, network-free task body."""
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent

RUNNER = '''"""HeptaRuntime Colab CPU verification; no market data or training."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import zipfile

PAYLOAD = __PAYLOAD__
EXPECTED_ARCHIVE = __ARCHIVE_SHA__
raw = base64.b64decode(PAYLOAD, validate=True)
assert hashlib.sha256(raw).hexdigest() == EXPECTED_ARCHIVE
root = Path.cwd() / "wsp_cpu_frozen_sources"
root.mkdir(exist_ok=False)
with zipfile.ZipFile(io.BytesIO(raw)) as archive:
    for entry in archive.infolist():
        path = Path(entry.filename)
        assert not path.is_absolute() and ".." not in path.parts
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(entry))

manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text())
def verify_sources():
    return all(hashlib.sha256((root / item["path"]).read_bytes()).hexdigest()
               == item["sha256"] for item in manifest)
assert verify_sources()
env = dict(os.environ)
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[key] = "1"
env["PYTHONDONTWRITEBYTECODE"] = "1"
commands = [
    ("admission", "qualify_prospective.py", "prospective_qualification.json"),
    ("primitives", "wsp_literature/reproduce_primitives.py",
     "wsp_literature/primitive_reproduction_results.json"),
    ("looped", "loopedwsp_reproduction/reproduce.py", "loopedwsp_reproduction/results.json"),
]
records = []
artifacts = []
start = time.perf_counter()
for name, script, output in commands:
    tick = time.perf_counter()
    command = [sys.executable, str(root / script)]
    try:
        result = subprocess.run(command, cwd=root, env=env, capture_output=True, timeout=180)
    except subprocess.TimeoutExpired as error:
        result = subprocess.CompletedProcess(command, 124, error.stdout or b"",
                                             (error.stderr or b"") + b"\\nSUBPROCESS_TIMEOUT\\n")
    record = {"name": name, "returncode": result.returncode,
              "wall_seconds": time.perf_counter() - tick,
              "source_sha256": hashlib.sha256((root / script).read_bytes()).hexdigest()}
    for stream, value in (("stdout", result.stdout), ("stderr", result.stderr)):
        log = root / (name + "." + stream + ".log")
        log.write_bytes(value)
        artifacts.append(log)
        record[stream + "_sha256"] = hashlib.sha256(value).hexdigest()
    path = root / output
    if path.exists():
        data = json.loads(path.read_text())
        artifacts.append(path)
        record["result_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        if name == "admission":
            record["summary"] = {"passed": data.get("passed"), "cases": len(data.get("cases", [])),
                                 "source_sha256": data.get("source_sha256")}
            record["expected_outcome"] = data.get("passed") is True and len(data.get("cases", [])) == 32
        elif name == "primitives":
            record["summary"] = data.get("summary")
            record["numpy_version"] = data.get("numpy_version")
            record["expected_outcome"] = data.get("status") == "completed" and len(data["linear_cases"]) + len(data["steering_cases"]) == 56
        else:
            record["summary"] = data.get("summary")
            record["numpy_version"] = data.get("numpy_version")
            m, h = data["summary"]["maze"], data["summary"]["hanoi"]
            record["expected_outcome"] = (data.get("status") == "completed"
                and (m["published_weights"]["cases"], m["published_weights"]["passed"]) == (9, 9)
                and (h["published_weights"]["cases"], h["published_weights"]["passed"]) == (10, 10)
                and (m["zero_shared_block"]["passed"], h["zero_shared_block"]["passed"]) == (1, 0))
    else:
        record["expected_outcome"] = False
    records.append(record)
    print(json.dumps({k: record[k] for k in ("name", "returncode", "wall_seconds", "expected_outcome")}), flush=True)
report = {"schema": "hepta.wsp.cloud-cpu-verification.v1", "python": sys.version,
          "platform": platform.platform(), "source_archive_sha256": EXPECTED_ARCHIVE,
          "sources_unchanged": verify_sources(), "cases": records,
          "wall_seconds": time.perf_counter() - start,
          "market_data": False, "GPU_requested": False, "training": False,
          "all_expected_outcomes": all(r["returncode"] == 0 and r["expected_outcome"] for r in records)}
report_path = Path("wsp_cloud_cpu_report.json")
report_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\\n")
with zipfile.ZipFile("wsp_cloud_cpu_evidence.zip", "w", zipfile.ZIP_DEFLATED) as bundle:
    for path in artifacts:
        bundle.write(path, str(path.relative_to(root)))
    bundle.write(root / "SOURCE_MANIFEST.json", "SOURCE_MANIFEST.json")
    bundle.write(report_path, report_path.name)
assert report["sources_unchanged"] and report["all_expected_outcomes"], "CLOUD_VERIFICATION_FAILED"
'''


def main():
    paths = [ROOT / "prospective.py", ROOT / "qualify_prospective.py"]
    for folder, selected in (
            ("wsp_literature", ("reproduce_primitives.py", "vendor_source_receipts.json")),
            ("loopedwsp_reproduction", ("reproduce.py", "provenance.json"))):
        paths.extend(ROOT / folder / item for item in selected)
        paths.extend(p for p in (ROOT / folder / "vendor").rglob("*")
                     if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc")
    manifest = []
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(paths):
            rel, raw = str(path.relative_to(ROOT)), path.read_bytes()
            info = zipfile.ZipInfo(rel, (2026, 12, 29, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, raw)
            manifest.append({"path": rel, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        info = zipfile.ZipInfo("SOURCE_MANIFEST.json", (2026, 12, 29, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, json.dumps(manifest, indent=2) + "\n")
    raw = buffer.getvalue()
    payload = base64.b64encode(raw).decode()
    archive_sha = hashlib.sha256(raw).hexdigest()
    source = RUNNER.replace("__PAYLOAD__", repr(payload)).replace("__ARCHIVE_SHA__", repr(archive_sha))
    compile(source, "cloud_task.py", "exec")
    assert len(source.encode()) <= 262144
    (OUT / "cloud_task.py").write_text(source)
    receipt = {"files": manifest, "archive_bytes": len(raw), "archive_sha256": archive_sha,
               "task_bytes": len(source.encode()), "task_sha256": hashlib.sha256(source.encode()).hexdigest(),
               "artifacts": ["wsp_cloud_cpu_report.json", "wsp_cloud_cpu_evidence.zip"],
               "requests_cpu_only": True, "contains_market_data_or_checkpoint": False}
    (OUT / "build_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({key: receipt[key] for key in ("archive_bytes", "task_bytes", "task_sha256")}))


if __name__ == "__main__":
    main()
