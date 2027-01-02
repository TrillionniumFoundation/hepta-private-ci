"""One frozen exact-iteration launch; no numerical retries or parameter changes."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback
import zipfile

FROZEN_COMMIT = "f03c95c35db0113596a7581683eade30a94842df"
MANIFEST_SHA = "038bb0245f59fc10781601eab0c487fd02c79fd8ef7d0d70f4431482e5169bf7"
ZIP_SHA = "04900a575d1d3ac936d076fc847e155331a525baa2d23197f978021836ffb618"
FILES = json.loads(r'''{"probability_exact_iteration_v1/run_exact_probability_iterations.py":{"sha256":"c87ff16b4b80015561ce965a5f3ef0d4556d0fe507b6e22819c8b5fadb6544dd","bytes":23828},"probability_exact_iteration_v1/EXACT_ITERATION_SPEC_V1.md":{"sha256":"12bd1dbf1a712b36d77811c2c7efbce47a23dd5b313f5b6fa5c09c3aeeee3fc8","bytes":8360},"probability_exact_iteration_v1/SOURCE_MANIFEST.json":{"sha256":"038bb0245f59fc10781601eab0c487fd02c79fd8ef7d0d70f4431482e5169bf7","bytes":3131},"probability_gap_exact_v1/probability_gap_exact.py":{"sha256":"9d8ec573836ee9c8421df6f2017d3b1ad305fe86698ead9af01ae363c3a54c00","bytes":12452},"probability_waterfill_v1/waterfill_exact.py":{"sha256":"a5ab58decd7075b787007296a1fd8abf663a15691b88c900c2ba8ed4f01bdecd","bytes":14368},"probability_waterfill_v1/verify_waterfill_exact.py":{"sha256":"9bc931e6da891149a832cd5022f6d91afb16706eb39e79d1f68083ba3c48e07c","bytes":14365}}''')
root = Path.cwd()
source_zip = root / "exact_iteration_source_v1.zip"
source = root / "exact_iteration_source_v1"
output = root / "exact_iteration_once_v1"
receipt_path = root / "PFT_EXACT_ITERATION_TASK_RESULT_V1.json"
archive_path = root / "PFT_EXACT_ITERATION_EVIDENCE_V1.zip"
started = time.perf_counter()
receipt = {"schema": "pft.exact-iteration.task-launch.v1", "status": "not-started",
           "source_commit": FROZEN_COMMIT, "manifest_sha256": MANIFEST_SHA,
           "source_archive_sha256": ZIP_SHA, "scientific_launches": 0,
           "automatic_retry": False, "actual_backend": "HeptaRuntime ROG operator process"}
def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
try:
    if receipt_path.exists() or archive_path.exists() or source.exists() or output.exists():
        raise RuntimeError("new task targets required")
    raw = source_zip.read_bytes()
    if len(raw) != 24771 or hashlib.sha256(raw).hexdigest() != ZIP_SHA:
        raise RuntimeError("source archive identity mismatch")
    source.mkdir(mode=0o700)
    with zipfile.ZipFile(source_zip) as z:
        if len(z.infolist()) != len(FILES) or set(z.namelist()) != set(FILES):
            raise RuntimeError("exact source roster mismatch")
        for name, meta in FILES.items():
            data = z.read(name)
            if len(data) != meta["bytes"] or hashlib.sha256(data).hexdigest() != meta["sha256"]:
                raise RuntimeError("source member identity mismatch: "+name)
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            write_new(path, data)
    command = [sys.executable, "-I", "-B",
               str(source/"probability_exact_iteration_v1/run_exact_probability_iterations.py"),
               "--source-root", str(source), "--output-dir", str(output),
               "--manifest-sha256", MANIFEST_SHA, "--frozen-commit", FROZEN_COMMIT]
    receipt["scientific_launches"] = 1
    before = time.perf_counter()
    run = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         timeout=230, check=False)
    receipt["runner_wall_seconds"] = time.perf_counter()-before
    receipt["runner_exit_code"] = run.returncode
    receipt["runner_stdout"] = run.stdout.decode("utf-8", errors="replace")
    receipt["runner_stderr"] = run.stderr.decode("utf-8", errors="replace")
    final = output/"FINAL.json"
    receipt["runner_final"] = json.loads(final.read_bytes()) if final.exists() else None
    receipt["status"] = ("gap_passed_both" if run.returncode == 0 and
                         (receipt["runner_final"] or {}).get("status") == "gap_passed_both"
                         else "not_passed")
except BaseException as error:
    receipt["status"] = "task_failure"
    receipt["failure"] = {"type": type(error).__name__, "message": str(error),
                          "traceback": traceback.format_exc()[-12000:]}
try:
    entries = []
    for directory, prefix in ((source, "source"), (output, "results")):
        if directory.exists():
            for path in sorted(directory.rglob("*")):
                if path.is_file():
                    data = path.read_bytes()
                    entries.append((prefix+"/"+path.relative_to(directory).as_posix(), data))
    if len(entries) > 32 or sum(len(data) for _,data in entries) > 40*1024*1024:
        raise RuntimeError("evidence archive budget")
    receipt["archive_members"] = [{"path": name, "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest()} for name, data in entries]
    with zipfile.ZipFile(archive_path, "x", compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in entries:
            z.writestr(name,data)
    archived = archive_path.read_bytes()
    receipt["archive"] = {"filename": archive_path.name, "bytes": len(archived),
        "sha256": hashlib.sha256(archived).hexdigest(), "files": len(entries)}
except BaseException as error:
    receipt["status"] = "evidence_failure"
    receipt["archive_failure"] = {"type": type(error).__name__, "message": str(error)}
receipt["outer_wall_seconds_before_receipt_serialization"] = time.perf_counter()-started
encoded = (json.dumps(receipt,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
write_new(receipt_path, encoded)
print(json.dumps({"status":receipt["status"],"scientific_launches":receipt["scientific_launches"],
                  "receipt":str(receipt_path),"archive":receipt.get("archive")},sort_keys=True))
raise SystemExit(0 if receipt["status"]=="gap_passed_both" else 1)
