"""Replay the two already observed v1 cases using v2; never fresh qualification."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

import numpy as np
import scipy


def serializable(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: serializable(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serializable(item) for item in value]
    return value


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(serializable(value), stream, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    from run_qualification import assess, SOURCE_PATHS, ROOT
    old_path = Path(__file__).resolve().parent.parent / "qvi_meanfield_v1/QUALIFICATION_PROTOCOL.json"
    old_sha = hashlib.sha256(old_path.read_bytes()).hexdigest()
    if old_sha != "3b4d1673d5ca1181d5ebd6cce7b8df90b5e5cb7555911da6406489b7897920f2":
        raise ValueError("frozen old development-replay protocol changed")
    old_protocol = json.loads(old_path.read_text())
    args.output.mkdir(parents=True, exist_ok=False)
    sources = {}
    for relative in SOURCE_PATHS:
        source, destination = ROOT / relative, args.output / "source_snapshot" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        sources[relative] = hashlib.sha256(source.read_bytes()).hexdigest()
    write(args.output / "development_freeze.json", {"schema": "hcsn.meanfield.v2.old-case-development.v1",
          "classification": "development_replay_of_observed_v1_cases", "new_qualification_run": False,
          "old_protocol_sha256": old_sha, "old_protocol": old_protocol, "source_sha256": sources,
          "versions": {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__}})
    started, results = time.perf_counter(), []
    for case in old_protocol["cases"]:
        directory = args.output / case["name"]
        directory.mkdir()
        try:
            report = assess(case, directory, old_protocol)
            results.append(report)
        except Exception as error:
            failure = {"case": case["name"], "passed": False, "type": type(error).__name__, "message": str(error)}
            write(directory / "case_failure.json", failure)
            results.append(failure)
    report = {"schema": "hcsn.meanfield.v2.old-case-development-summary.v1",
              "classification": "development_replay_of_observed_v1_cases", "new_qualification_run": False,
              "cases": results, "passed": all(case["passed"] for case in results),
              "science_and_persistence_seconds": time.perf_counter() - started}
    write(args.output / "development_summary.json", report)
    print(json.dumps({key: report[key] for key in ("classification", "passed", "science_and_persistence_seconds")}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
