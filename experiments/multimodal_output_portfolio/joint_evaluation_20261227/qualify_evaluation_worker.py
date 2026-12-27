"""Exercise wrapper failure preservation without accessing any benchmark data."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import zipfile

import evaluation_worker_template as worker


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def qualify(output):
    previous = Path.cwd()
    checks = {}
    with tempfile.TemporaryDirectory(prefix="ndu_eval_worker_qualification_", dir=output.parent) as root:
        os.chdir(root)
        worker.CONFIG = {"phase": "prepare", "study": "r2", "seed": 1103,
                         "registered_shard_starts": list(range(0, 10000, 1000)),
                         "shard_starts": list(range(0, 10000, 1000)),
                         "work_name": "work", "receipt_name": "receipt.json", "artifact_name": "artifact.zip",
                         "max_artifact_bytes": 160000, "internal_wall_seconds": 540,
                         "files": {"PUBLICATION.json": {"sha256": "qualification intentionally has no valid gate"}}}
        worker.materialize = lambda work: None

        def reject_predata_gate(work):
            raise ValueError("Qualification: incomplete gate must stop before data access")

        worker.frozen_context = reject_predata_gate
        status = worker.main()
        receipt = json.loads(Path("receipt.json").read_text())
        with zipfile.ZipFile("artifact.zip") as archive:
            failure = json.loads(archive.read("evidence/FAILED_RUN.json"))
            checks["predata_failure_preserved"] = (status == 1 and receipt["status"] == "failed"
                and receipt["mnist_download_attempted"] is False and receipt["mnist_parse_success"] is False
                and archive.testzip() is None and failure["partial_files_retained"] is True)
        nonzero = worker.run_child([sys.executable, "-c", "import sys; print('qualified stdout'); print('qualified stderr',file=sys.stderr); sys.exit(9)"],
                                  Path("work/logs/nonzero"), 5)
        checks["nonzero_child_keeps_both_logs"] = (nonzero["exit_code"] == 9
            and "qualified stdout" in Path(nonzero["stdout"]).read_text()
            and "qualified stderr" in Path(nonzero["stderr"]).read_text())
        timeout = worker.run_child([sys.executable, "-c", "import time; time.sleep(2)"], Path("work/logs/timeout"), 0.02)
        checks["timeout_retains_logs_and_status"] = (timeout["exit_code"] == 124
            and Path(timeout["stdout"]).is_file() and Path(timeout["stderr"]).is_file())
        Path("work/outputs/shard_00000_01000").mkdir(parents=True)
        Path("work/outputs/shard_00000_01000/PARTIAL.txt").write_text("Deliberate incomplete qualification artifact, no evaluation output.\n")
        worker.checkpoint(Path("work"), receipt, time.monotonic())
        with zipfile.ZipFile("artifact.zip") as archive:
            checks["partial_output_and_logs_collected"] = (archive.testzip() is None
                and "outputs/shard_00000_01000/PARTIAL.txt" in archive.namelist()
                and "logs/nonzero.stderr.log" in archive.namelist())
        prior_hash = digest("artifact.zip")
        receipt["completed_shards"] = [0]
        Path("work/evidence/oversize.bin").write_bytes(os.urandom(64000))
        try:
            worker.checkpoint(Path("work"), receipt, time.monotonic())
        except RuntimeError:
            current = json.loads(Path("receipt.json").read_text())
            checks["quota_preserves_prior_zip_and_uncollected_work"] = (
                digest("artifact.zip") == prior_hash and Path("work/UNCOLLECTED_ARTIFACT.zip").is_file()
                and current["completed_shards"] == [] and current["uncollected_completed_shards"] == [0]
                and current["uncollected_work_retained"] is True)
        else:
            checks["quota_preserves_prior_zip_and_uncollected_work"] = False
        os.chdir(previous)
    result = {"schema": "hepta.ndu.evaluation-wrapper-qualification.v1", "passed": all(checks.values()),
              "checks": checks, "network_called": False, "mnist_accessed": False,
              "source_sha256": {name: digest(Path(__file__).with_name(name)) for name in
                                 ("evaluation_worker_template.py", "build_evaluation_workers.py", "qualify_evaluation_worker.py")},
              "scope": "Wrapper exception, subprocess status/logs, timeout, closed partial ZIP and quota behavior. The gate failure is injected for this isolated control-flow qualification, not a scientific publication assertion."}
    with output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "output": str(output)}), flush=True)
    if not result["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    qualify(args.output.resolve())
