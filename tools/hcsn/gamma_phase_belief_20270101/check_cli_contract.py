"""Process-level exit-contract fixtures only; never execute scientific sources."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

GATES = (
    "fraction_enclosures", "cumulative_monotone", "forecast_immutable",
    "integral_agreement", "main_width", "interval_validity", "input_boundaries",
    "truncation_budget_at_complete_width_limit",
    "retained_f64_width_at_complete_width_limit",
)
SOURCE_NAMES = ("PROTOCOL_V1.md", "THEORY_ZH.md", "model.py", "oracles.py",
                "qualify.py", "weights_source.json", "freeze_manifest_v1.json")
FROZEN_SHA = "d14f01b44c3638e0d2a79345469ee07b298d46a409d3c9c776733f438e63f4ee"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--launcher", type=Path, required=True)
    parser.add_argument("--original-directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    launcher = args.launcher.resolve()
    originals = args.original_directory.resolve()
    source_before = launcher.read_bytes()
    frozen_raw = (originals / "freeze_manifest_v1.json").read_bytes()
    if sha(frozen_raw) != FROZEN_SHA:
        raise ValueError("original frozen manifest identity")
    frozen = json.loads(frozen_raw)
    for name, expected in frozen["files"].items():
        if sha((originals / name).read_bytes()) != expected:
            raise ValueError("original source identity " + name)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    hostile = output / "hostile"
    hostile.mkdir()
    marker = hostile / "IMPORT_MARKER"
    sentinel = f"open({str(marker)!r}, 'w').write(__name__)\nraise RuntimeError('fixture import')\n"
    for name in ("json", "hashlib", "model", "oracles", "numpy", "scipy"):
        (hostile / (name + ".py")).write_text(sentinel)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(hostile)
    started = time.monotonic()
    observations = []
    base = {"schema": "hepta.gamma-phase.qualification.v1",
            "gates": dict.fromkeys(GATES, True), "all_gates_pass": True,
            "fixture_only": True, "full_fixture_payload": {"retained": [1, 2, 3]}}
    cases = [("accepted", json.dumps(base), 0)]
    bad = copy.deepcopy(base)
    bad["gates"][GATES[0]] = False
    bad["all_gates_pass"] = False
    cases.append(("false_gate", json.dumps(bad), 1))
    bad = copy.deepcopy(base)
    del bad["gates"][GATES[0]]
    cases.append(("missing_gate", json.dumps(bad), 2))
    bad = copy.deepcopy(base)
    bad["gates"]["unregistered_gate"] = True
    cases.append(("extra_gate", json.dumps(bad), 2))
    for name, value in (("integer_one", 1), ("string_true", "true")):
        bad = copy.deepcopy(base)
        bad["gates"][GATES[0]] = value
        cases.append((name, json.dumps(bad), 2))
    bad = copy.deepcopy(base)
    del bad["all_gates_pass"]
    cases.append(("missing_aggregate", json.dumps(bad), 2))
    bad = copy.deepcopy(base)
    bad["all_gates_pass"] = False
    cases.append(("inconsistent_aggregate", json.dumps(bad), 2))
    duplicate = json.dumps(base).replace('"fraction_enclosures": true',
        '"fraction_enclosures": false, "fraction_enclosures": true')
    cases.append(("duplicate_key", duplicate, 2))
    bad = copy.deepcopy(base)
    bad["extra_value"] = float("nan")
    cases.append(("nonfinite_constant", json.dumps(bad), 2))

    def invoke(name, command, expected, retained_path=None, json_receipt=True):
        if time.monotonic() - started >= 60:
            raise TimeoutError("fixture total wall budget")
        before = retained_path.read_bytes() if retained_path else None
        completed = subprocess.run(command, cwd=hostile, env=env,
                                   capture_output=True, timeout=5, check=False)
        (output / (name + ".stdout")).write_bytes(completed.stdout)
        (output / (name + ".stderr")).write_bytes(completed.stderr)
        record = {"name": name, "expected_exit": expected,
                  "actual_exit": completed.returncode,
                  "stdout_bytes": len(completed.stdout),
                  "stderr_bytes": len(completed.stderr),
                  "stdout_sha256": sha(completed.stdout),
                  "stderr_sha256": sha(completed.stderr)}
        if json_receipt:
            text = completed.stdout if expected in (0, 1) else completed.stderr
            receipt = json.loads(text)
            record["cli_receipt"] = receipt
            if receipt.get("candidate_namespace_loaded") is not False:
                raise AssertionError("candidate import in contract fixture")
        record["input_unchanged"] = (
            retained_path.read_bytes() == before if retained_path else True)
        record["hostile_import_absent"] = not marker.exists()
        observations.append(record)
        (output / (name + ".receipt.json")).write_text(
            json.dumps(record, sort_keys=True, indent=2) + "\n")
        if (completed.returncode != expected or not record["input_unchanged"]
                or not record["hostile_import_absent"]
                or len(completed.stdout) + len(completed.stderr) > 65536):
            raise AssertionError("process contract failed: " + name)

    for name, text, expected in cases:
        path = output / (name + ".input.json")
        path.write_text(text + "\n")
        invoke(name, [sys.executable, "-I", "-B", str(launcher),
                      "--check-saved", str(path)], expected, path)
    invoke("requires_isolated_mode",
           [sys.executable, "-B", str(launcher), "--check-saved",
            str(output / "accepted.input.json")], 2, json_receipt=False)

    for name, mode in (("source_mismatch_before_import", "mismatch"),
                       ("original_output_preserved_before_import", "existing")):
        work = output / name
        work.mkdir()
        target = work / "qualify_cli_v2.py"
        target.write_bytes(source_before)
        for filename in SOURCE_NAMES:
            shutil.copyfile(originals / filename, work / filename)
        if mode == "mismatch":
            # Explicit hostile fixture, not altered scientific execution.
            (work / "model.py").write_text(sentinel)
            retained_path = work / "model.py"
        else:
            retained_path = work / "results_v1.json"
            retained_path.write_text(json.dumps(base) + "\n")
        invoke(name, [sys.executable, "-I", "-B", str(target)], 2, retained_path)
        if (work / "__pycache__").exists():
            raise AssertionError("candidate bytecode was written")
    if len(observations) != 13 or launcher.read_bytes() != source_before:
        raise AssertionError("fixture count or source changed")
    for name, expected in frozen["files"].items():
        if sha((originals / name).read_bytes()) != expected:
            raise AssertionError("original source changed")
    result = {"schema": "hepta.gamma-phase.cli-contract-fixtures.v1",
              "accepted": True, "process_cases": len(observations),
              "records": observations, "launcher_sha256": sha(source_before),
              "original_scientific_driver_calls": 0, "model_calls": 0,
              "qualification_panel_reexecutions": 0, "provider_calls": 0,
              "fixture_only": True,
              "elapsed_through_contract_checks": time.monotonic() - started}
    raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with (output / "RESULT.json").open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if time.monotonic() - started >= 65:
        raise TimeoutError("fixture final custody wall budget")
    print(json.dumps({"accepted": True, "process_cases": len(observations),
                      "result_bytes": len(raw), "result_sha256": sha(raw),
                      "scientific_calls": 0}))


if __name__ == "__main__":
    main()
