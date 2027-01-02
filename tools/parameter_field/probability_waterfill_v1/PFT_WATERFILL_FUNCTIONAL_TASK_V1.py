"""Frozen exact-waterfill functional task; one supervised original test suite."""
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback
import zipfile

SOURCE_COMMIT = "d2688d0dcd97878401f868305faf628870e79f3c"
SOURCE_ZIP_SHA256 = "23912d6dabe0d180f7a7260c7cbf2c189093a62a43fa656f1b1d6da847f9bb68"
FREEZE_SHA256 = "daa29e0e646807277c4989162ca545712dc2800fda3e8a3a08d595f3ea996b3d"
EXPECTED_FILES = {"README.md", "RUNNER_SOURCE_FREEZE.json", "RUNNER_SPEC.md",
    "RUNNER_STATIC_PARSE.json", "RUNNER_STATIC_REVIEW.md", "SOURCE_FREEZE.json",
    "SPEC.md", "STATIC_PARSE.json", "STATIC_REVIEW.md", "run_waterfill_once.py",
    "test_waterfill_exact.py", "verify_waterfill_exact.py", "waterfill_exact.py",
    "waterfill_run_audit.py"}
cwd = Path.cwd()
source_zip = cwd/"waterfill_source_v1.zip"
source_dir = cwd/"waterfill_source_v1"
output_dir = cwd/"waterfill_once_v1"
result_path = cwd/"PFT_WATERFILL_FUNCTIONAL_TASK_RESULT_V1.json"
archive_path = cwd/"PFT_WATERFILL_FUNCTIONAL_EVIDENCE_V1.zip"
if any(p.exists() for p in (source_dir, output_dir, result_path, archive_path)):
    raise FileExistsError("Do not overwrite or repeat an earlier functional attempt")
start = time.perf_counter()
report = {"schema":"pft.waterfill.functional-task.v1", "status":"failed",
    "source_commit":SOURCE_COMMIT, "source_zip_sha256":SOURCE_ZIP_SHA256,
    "runner_freeze_sha256":FREEZE_SHA256, "actual_backend":"HeptaRuntime operator host",
    "platform":platform.platform(), "python":sys.version,
    "automatic_retry":False, "quality_dataset_reads":0, "consensus_credit":0}
try:
    if source_zip.stat().st_size > 1048576:
        raise ValueError("Source archive byte budget")
    raw = source_zip.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_ZIP_SHA256:
        raise ValueError("Source archive identity mismatch")
    with zipfile.ZipFile(source_zip) as bundle:
        members = bundle.infolist()
        if len(members) != len(EXPECTED_FILES) or {x.filename for x in members} != EXPECTED_FILES:
            raise ValueError("Source archive exact path coverage")
        if sum(x.file_size for x in members) > 1048576:
            raise ValueError("Expanded source byte budget")
        source_dir.mkdir()
        for member in members:
            content = bundle.read(member)
            if len(content) != member.file_size:
                raise ValueError("Source member length")
            with (source_dir/member.filename).open("xb") as handle:
                handle.write(content)
    report["source_archive_verified"] = True
    argv = [sys.executable, "-I", "-B", str(source_dir/"run_waterfill_once.py"),
            "--output", str(output_dir), "--freeze-sha256", FREEZE_SHA256]
    child = subprocess.run(argv, cwd=source_dir, capture_output=True, text=True, timeout=210)
    report["launcher"] = {"exit_code":child.returncode,"stdout":child.stdout,"stderr":child.stderr}
    for name in ("SUPERVISOR_RESULT.json", "WORKER_RESULT.json"):
        path = output_dir/name
        if path.exists() and path.stat().st_size <= 2097152:
            raw = path.read_bytes()
            report[name] = json.loads(raw)
            report[name+"_sha256"] = hashlib.sha256(raw).hexdigest()
        else:
            report[name] = None
    if (child.returncode == 0 and report["SUPERVISOR_RESULT.json"]
            and report["SUPERVISOR_RESULT.json"].get("status") == "passed"
            and report["WORKER_RESULT.json"] and report["WORKER_RESULT.json"].get("status") == "passed"):
        report["status"] = "passed"
except BaseException:
    report["exception"] = traceback.format_exc()
try:
    if output_dir.exists():
        paths = sorted(p for p in output_dir.rglob("*") if p.is_file())
        total = sum(p.stat().st_size for p in paths)
        if total > 40*1024*1024:
            raise ValueError("Evidence packaging byte budget")
        with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as bundle:
            for path in paths:
                if path.is_symlink():
                    raise ValueError("Unexpected evidence symlink")
                bundle.write(path, str(path.relative_to(output_dir)))
        raw = archive_path.read_bytes()
        report["evidence_archive"] = {"filename":archive_path.name,
            "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "uncompressed_bytes":total,"files":len(paths)}
except BaseException:
    report["packaging_exception"] = traceback.format_exc()
    report["status"] = "failed"
report["outer_wall_seconds_before_result_serialization"] = time.perf_counter()-start
with result_path.open("x", encoding="utf-8") as handle:
    json.dump(report, handle, sort_keys=True, separators=(",", ":"), allow_nan=False)
    handle.write("\n")
print(json.dumps({"status":report["status"],"output":str(result_path),
                  "archive":report.get("evidence_archive"),"source_commit":SOURCE_COMMIT}))
raise SystemExit(0 if report["status"] == "passed" else 1)

