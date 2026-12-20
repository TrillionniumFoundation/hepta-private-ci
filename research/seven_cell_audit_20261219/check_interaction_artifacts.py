"""Exercise cold interaction verification against real saved study artifacts.

Copies the selected run to new directories for deliberate finite score changes.
The original source, labels, models and experiment outputs are read only.
"""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    original, source = args.run.resolve(), args.source.resolve()
    if output.is_relative_to(original) or output.is_relative_to(source):
        raise ValueError("checks must be outside the original inputs")
    output.mkdir(parents=True, exist_ok=False)
    verifier = (
        Path(__file__).resolve().parents[2]
        / "scripts/hepta_cells/joint_continual_interaction_verify.py"
    )
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    records = []
    for field in (None, "nll", "interaction", "bound"):
        name = field or "unchanged"
        run = original
        if field is not None:
            run = output / name
            shutil.copytree(original, run)
            case = sorted(p for p in run.iterdir() if p.is_dir())[0]
            target = case / "CONFIRMATION.json"
            report = json.loads(target.read_text())
            row = report["arms"]["sequential"]["interactions"][0]
            if field == "nll":
                row[field][0] += 0.125
            else:
                row[field] += 0.125
            target.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
        command = [
            sys.executable,
            "-B",
            str(verifier),
            "--run",
            str(run),
            "--source",
            str(source),
            "--output",
            str(output / (name + "-receipt.json")),
        ]
        started = time.perf_counter()
        process = subprocess.run(command, capture_output=True, env=env, timeout=120)
        (output / (name + ".stdout")).write_bytes(process.stdout)
        (output / (name + ".stderr")).write_bytes(process.stderr)
        receipt = json.loads((output / (name + "-receipt.json")).read_text())
        passed = (
            (process.returncode == 0 and receipt["status"] == "VERIFIED")
            if field is None
            else (
                process.returncode == 1
                and receipt["status"] == "REJECTED"
                and "interaction " + field + " differs" in receipt["error"]
            )
        )
        records.append(
            dict(
                case=name,
                passed=passed,
                exit_code=process.returncode,
                status=receipt["status"],
                error=receipt.get("error"),
                wall_seconds=time.perf_counter() - started,
            )
        )
    result = dict(
        passed=all(r["passed"] for r in records),
        checks=records,
        original_run=str(original),
        frozen_source=str(source),
        scope="one actual saved study with unchanged control and three finite score corruptions; no new training",
    )
    with (output / "RESULT.json").open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(json.dumps(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
