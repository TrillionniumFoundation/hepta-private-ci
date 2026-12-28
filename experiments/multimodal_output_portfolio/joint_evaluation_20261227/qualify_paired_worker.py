"""Bounded-log and complete-container qualification; no benchmark data read."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace
import zipfile

import numpy as np
import paired_evaluation_worker_template as worker

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def qualify(args):
    original = Path.cwd()
    checks, details = {}, {}
    schema = json.loads(Path(__file__).with_name("PAIRED_ARTIFACT_ARRAY_BUDGET.json").read_text())
    with tempfile.TemporaryDirectory(dir=args.output.parent, prefix="paired_transport_qualification_") as temporary:
        os.chdir(temporary)
        small = worker.run_child([sys.executable, "-c", "import sys; print('stdout intact'); print('stderr intact',file=sys.stderr); sys.exit(9)"], Path("logs/nonzero"), 5)
        checks["nonzero_logs_intact"] = (small["exit_code"] == 9 and not small["logs_truncated"]
            and Path(small["stdout"]).read_text() == "stdout intact\n" and Path(small["stderr"]).read_text() == "stderr intact\n")
        timed = worker.run_child([sys.executable, "-c", "import time; time.sleep(2)"], Path("logs/timeout"), 0.02)
        checks["owned_timeout_retains_logs"] = timed["exit_code"] == 124 and not timed["logs_truncated"]
        noisy = worker.run_child([sys.executable, "-c", "import os; os.write(1,b'x'*(2*1024*1024)); os.write(2,b'y'*(2*1024*1024))"], Path("logs/noisy"), 5)
        checks["log_budget_stops_process_without_truncating_emitted_bytes"] = (noisy["exit_code"] == 137
            and noisy["termination_reason"] == "log_budget_stop" and not noisy["logs_truncated"]
            and max(noisy["log_bytes"].values()) <= worker.LOG_COLLECTED_BOUND
            and all(Path(noisy[key]).stat().st_size == noisy["log_bytes"][key] for key in ("stdout", "stderr")))
        details["log_stop"] = noisy
        budget = worker.artifact_budget(4)
        worker.CONFIG = {"seed": 1103, "group_starts": [0, 1000, 2000, 3000],
            "shard_starts": [0, 1000, 2000, 3000], "work_name": "predata_work",
            "artifact_name": "predata.zip", "receipt_name": "predata.json", "budget": budget,
            "files": {"PUBLICATION.json": {"sha256": "isolated-incomplete-gate"},
                      "EXPECTED_DATA_IDENTITY.json": {"sha256": "not-read"}}}
        def rejected(_):
            raise ValueError("Isolated qualification rejects incomplete publication")
        worker.load_helper = lambda _: SimpleNamespace(materialize=lambda path: None, frozen_context=rejected)
        status = worker.main()
        receipt = json.loads(Path("predata.json").read_text())
        with zipfile.ZipFile("predata.zip") as archive:
            checks["predata_failure_keeps_receipt_and_zip"] = (status == 1 and not receipt["mnist_download_attempted"]
                and not receipt["mnist_parse_success"] and receipt["completed_pairs"] == []
                and "evidence/FAILED_RUN.json" in archive.namelist() and archive.testzip() is None)
        rng = np.random.default_rng(2026122706)
        files, maximum_header, maximum_expansion = [], 0, 0
        for study in ("r2", "r3"):
            structure = schema["schemas"][study]
            strategies = structure["law"]["moment"]["shape"][0]
            width = structure["constant_strategy_name_bytes_per_shard"] // (2 * strategies * 4)
            for kind in ("law", "actual"):
                arrays = {}
                for name, info in structure[kind].items():
                    shape = info["shape"].copy()
                    shape[1] = 1000
                    dtype = np.dtype(info["dtype"])
                    raw = rng.integers(0, 256, int(np.prod(shape)) * dtype.itemsize, dtype=np.uint8)
                    arrays[name] = raw.view(dtype).reshape(shape)
                arrays.update(id=np.arange(1000, dtype=np.int64), names=np.array(["X" * width] * strategies))
                path = Path(study + "_" + kind + ".npz")
                np.savez_compressed(path, **arrays)
                files.append(path)
                with zipfile.ZipFile(path) as archive:
                    for name, value in arrays.items():
                        info = archive.getinfo(name + ".npy")
                        maximum_header = max(maximum_header, info.file_size - value.nbytes)
                        maximum_expansion = max(maximum_expansion, info.compress_size - info.file_size)
        work = Path("full_allowance_work")
        for first in (0, 1000, 2000, 3000):
            destination = work / "outputs" / ("pair_" + str(first))
            destination.mkdir(parents=True)
            for file in files:
                shutil.copyfile(file, destination / file.name)
        (work / "evidence").mkdir()
        (work / "logs").mkdir()
        (work / "evidence/METADATA_ALLOWANCE.bin").write_bytes(os.urandom(budget["all_scientific_diagnostic_and_provenance_json_allowance"]))
        (work / "logs/LOG_ALLOWANCE.bin").write_bytes(os.urandom(budget["all_child_logs_allowance"]))
        worker.CONFIG.update(artifact_name="full_allowance.zip", receipt_name="full_allowance.json")
        state = {"phase": "synthetic_transport_qualification", "status": "qualification_only",
                 "completed_pairs": [], "benchmark_data_read": False}
        worker.checkpoint(work, state, time.monotonic())
        archive_bytes = Path("full_allowance.zip").stat().st_size
        receipt_bytes = Path("full_allowance.json").stat().st_size
        with zipfile.ZipFile("full_allowance.zip") as archive:
            checks["incompressible_schema_full_json_log_allowances_fit"] = (archive.testzip() is None
                and archive_bytes + receipt_bytes < budget["total_bound_bytes"] < budget["artifact_limit_bytes"])
        checks["per_array_header_expansion_allowance_verified"] = maximum_header + maximum_expansion + 1024 < 3072
        details["container_probe"] = {"source": "Incompressible synthetic bytes using frozen array dtypes/shapes; no model/data-quality result",
            "maximum_npy_header_bytes": maximum_header, "maximum_deflate_expansion_per_array": maximum_expansion,
            "outer_zip_bytes_with_full_metadata_and_log_allowances": archive_bytes,
            "receipt_bytes": receipt_bytes, "budget": budget}
        os.chdir(original)
    result = {"schema": "hepta.ndu.paired-worker-qualification.v1", "passed": all(checks.values()),
              "checks": checks, "details": details, "network_called": False, "benchmark_data_parsed": False,
              "source_sha256": {name: digest(Path(__file__).with_name(name)) for name in
                ("paired_evaluation_worker_template.py", "build_paired_evaluation_workers.py", "qualify_paired_worker.py", "PAIRED_ARTIFACT_ARRAY_BUDGET.json")}}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "output": str(args.output), "checks": checks}), flush=True)
    if not result["passed"]:
        raise SystemExit(2)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    arguments.output = arguments.output.resolve()
    qualify(arguments)
