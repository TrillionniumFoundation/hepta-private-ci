"""Fresh-process smoke on deterministic, nonformal data; keeps every attempt."""

import argparse
import datetime
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

try:
    import resource
except ImportError:
    resource = None


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    here = Path(__file__).resolve().parent
    repo = here.parents[2]
    snapshot = output / "SOURCE_SNAPSHOT"
    snapshot.mkdir()
    for path in here.iterdir():
        if path.is_file() and path.suffix in (".py", ".json", ".md"):
            shutil.copyfile(path, snapshot / path.name)
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # Deliberate working-copy paths: frozen bootstrap must still resolve all
    # protected imports from the frozen tree, before executing package code.
    env["PYTHONPATH"] = os.pathsep.join(
        [
            str(repo / "scripts"),
            str(here),
            str(repo / "research/seven_cell_audit_20261219/calibrated_fresh"),
        ]
    )
    root = output / "study"
    calls = []

    def run(script, stage, extra, ok=True):
        argv = [sys.executable, "-B", str(script), stage, "--root", str(root), *extra]
        start = time.perf_counter()
        utc = datetime.datetime.now(datetime.UTC).isoformat()
        prior = resource.getrusage(resource.RUSAGE_CHILDREN) if resource else None
        done = subprocess.run(
            argv,
            cwd=repo,
            env=env,
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
        after = resource.getrusage(resource.RUSAGE_CHILDREN) if resource else None
        record = {
            "argv": argv,
            "utc_start": utc,
            "utc_end": datetime.datetime.now(datetime.UTC).isoformat(),
            "wall_seconds": time.perf_counter() - start,
            "exit_code": done.returncode,
            "child_cpu_seconds": (
                after.ru_utime + after.ru_stime - prior.ru_utime - prior.ru_stime
            )
            if after
            else None,
            "stdout": done.stdout,
            "stderr": done.stderr,
            "expected_success": ok,
        }
        path = output / f"RUN_{len(calls):02d}_{stage}.json"
        path.write_text(json.dumps(record, indent=2) + "\n")
        calls.append(record)
        if (done.returncode == 0) != ok:
            raise AssertionError("unexpected stage status: " + stage)
        return json.loads(done.stdout.strip().splitlines()[-1]) if ok else None

    try:
        initialized = run(
            here / "run.py",
            "init",
            ["--fixture", "--publication-commit", "unpublished-deterministic-fixture"],
        )
        source = initialized["result"]["source_pin"]
        frozen = (
            root
            / "source/research/seven_cell_audit_20261220_continuation/learning_method/run.py"
        )
        prefix = ["--source-pin", source]
        run(frozen, "fit", ["--source-pin", "0" * 64, "--case-index", "0"], ok=False)
        assert not (root / "cases").exists()
        run(frozen, "fit", [*prefix, "--seed-index", "0"])
        candidate = run(frozen, "seal-candidates", prefix)["result"]["candidate_pin"]
        run(frozen, "calibrate", [*prefix, "--candidate-pin", "0" * 64], ok=False)
        assert not (root / "calibration").exists()
        calibrated = run(frozen, "calibrate", [*prefix, "--candidate-pin", candidate])
        calibration = calibrated["result"]["calibration_pin"]
        run(
            frozen,
            "confirm",
            [*prefix, "--candidate-pin", candidate, "--calibration-pin", "0" * 64],
            ok=False,
        )
        assert not (root / "confirmation").exists()
        finished = run(
            frozen,
            "confirm",
            [*prefix, "--candidate-pin", candidate, "--calibration-pin", calibration],
        )
        result = json.loads((root / "RESULT.json").read_text())
        report = json.loads((root / "REPORT.json").read_text())
        manifest = json.loads((root / "SOURCE_MANIFEST.json").read_text())
        assert result["fixture"] and len(result["cases"]) == 1
        assert result["executed_dense_mac"]["training"] == 121412532
        assert result["executed_dense_mac"]["confirmation"] == 980736
        assert result["primary"]["seeds"][0]["seed"] == 82593
        for group in report["groups"].values():
            uniform = group["uniform:uniform"]["mean"]
            assert (
                abs(uniform["nll"] - math.log(2)) < 1e-14 and uniform["brier"] == 0.25
            )
        for name, row in manifest["files"].items():
            assert sha(root / "source" / name) == row["sha256"]
        case = json.loads((root / "cases/82593-0/RECORD.json").read_text())
        imports = case["timing"]["imported_sources"]
        assert (
            "hepta_pred1.models" in imports
            and "hepta_cells.joint_continual_support" in imports
        )
        assert all(value["origin"] in manifest["files"] for value in imports.values())
        report_out = {
            "status": "PASS",
            "formal_data_generated": False,
            "reserved_seeds_used": False,
            "source_pin": source,
            "candidate_pin": candidate,
            "calibration_pin": calibration,
            "result_sha256": finished["result"]["result_sha256"],
            "negative_stage_guards": 3,
            "fresh_process_calls": len(calls),
            "working_copy_import_shadow_prevented": True,
            "total_child_wall_seconds": sum(v["wall_seconds"] for v in calls),
            "case_fit_wall_seconds": calls[2]["wall_seconds"],
        }
        (output / "RESULT.json").write_text(json.dumps(report_out, indent=2) + "\n")
        print(json.dumps(report_out, sort_keys=True))
    except Exception as error:
        (output / "FAILURE.json").write_text(
            json.dumps(
                {
                    "error": repr(error),
                    "completed_calls": len(calls),
                    "formal_data_generated": False,
                },
                indent=2,
            )
            + "\n"
        )
        raise


if __name__ == "__main__":
    main()
