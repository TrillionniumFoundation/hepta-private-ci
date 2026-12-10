"""Launch one frozen bounded preflight, and package all originals on return."""

import base64
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import tarfile
import time


def child_cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime+r.ru_stime


def main():
    start_wall = time.perf_counter()
    start_child = child_cpu()
    root = Path.cwd()
    job = base64.b64decode(JOB_BASE64, validate=True)
    if hashlib.sha256(job).hexdigest() != JOB_SHA256:
        raise ValueError("frozen job bytes mismatch")
    job_path = root / "feedback_budget_job.py"
    with job_path.open("xb") as stream:
        stream.write(job)
    output = root / "feedback_budget_output"
    with (root / "feedback_budget_job.stdout").open("xb") as stdout, (root / "feedback_budget_job.stderr").open("xb") as stderr:
        try:
            p = subprocess.run([sys.executable, str(job_path), "--output-dir", str(output)],
                cwd=root, stdout=stdout, stderr=stderr, check=False, timeout=180)
            returncode, status = p.returncode, "returned"
        except subprocess.TimeoutExpired:
            returncode, status = 124, "timeout_after_180_seconds_no_retry"
        except BaseException as error:
            returncode, status = 125, f"launcher_exception:{type(error).__name__}:{error}"
    own_bytes = Path(__file__).read_bytes()
    receipt = dict(schema="hepta.feedback-budget-preflight-launch.v1", job_sha256=JOB_SHA256,
        launcher_sha256=hashlib.sha256(own_bytes).hexdigest(), job_returncode=returncode,
        subprocess_status=status, wall_seconds_through_job=time.perf_counter()-start_wall,
        launcher_cpu_seconds_since_process_start=time.process_time(), complete_reaped_child_cpu_seconds=child_cpu()-start_child,
        cost_scope="Child total includes complete waited job and its reaped descendants. Do not add nested worker reports. Archive/last serialization appear in final stdout accounting.")
    receipt_path = root / "feedback_budget_launch_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2)+"\n")
    source_copy = root / "feedback_budget_launcher_source.py"
    source_copy.write_bytes(own_bytes)
    archive_path = root / "feedback_budget_evidence.tar.gz"
    with archive_path.open("xb") as raw_archive:
        with tarfile.open(fileobj=raw_archive, mode="w:gz") as archive:
            for path in (job_path, source_copy, receipt_path, root/"feedback_budget_job.stdout", root/"feedback_budget_job.stderr"):
                archive.add(path, arcname=path.name)
            if output.exists():
                archive.add(output, arcname=output.name)
    raw = archive_path.read_bytes()
    print(json.dumps(dict(artifact=archive_path.name, artifact_path=str(archive_path), bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(), job_sha256=JOB_SHA256,
        launcher_sha256=receipt["launcher_sha256"], job_returncode=returncode, subprocess_status=status,
        final_launcher_cpu_seconds_since_process_start=time.process_time(),
        complete_reaped_child_cpu_seconds=child_cpu()-start_child,
        final_wall_seconds_including_archive=time.perf_counter()-start_wall), sort_keys=True), flush=True)
    return returncode


if __name__ == "__main__":
    raise SystemExit(main())
