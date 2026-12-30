"""Read-only identities/receipt check; does not rerun cases, models, or native code."""

import hashlib
import json
from pathlib import Path


BASE = Path(__file__).resolve().parent
REPO = BASE.parents[2]


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inside(base, name):
    path = (base / name).resolve()
    need(path.is_relative_to(BASE), "evidence path escapes package")
    need(path.is_file(), "missing evidence: " + name)
    return path


def check_record(base, item):
    path = inside(base, item["path"])
    need(path.stat().st_size == item["bytes"], "length mismatch: " + item["path"])
    need(sha(path) == item["sha256"], "hash mismatch: " + item["path"])
    return path


def verify():
    manifest = read(BASE / "PUBLIC_FILES.json")
    seen = set()
    for item in manifest["files"]:
        need(item["path"] not in seen, "duplicate public path")
        seen.add(item["path"])
        need(item["bytes"] <= 512000, "oversized public blob")
        path = check_record(REPO, item)
        need("private" not in path.relative_to(BASE).parts, "private file listed")
        need("__pycache__" not in path.relative_to(BASE).parts, "cache listed")
    actual = {
        str(path.relative_to(REPO))
        for path in BASE.rglob("*")
        if path.is_file()
        and "private" not in path.relative_to(BASE).parts
        and "__pycache__" not in path.relative_to(BASE).parts
        and path.name != "PUBLIC_FILES.json"
    }
    need(seen == actual, "public manifest not exact")
    for freeze_name in ("SOURCE_FREEZE.json", "METRIC_BIAS_FREEZE.json"):
        for item in read(BASE / freeze_name)["files"]:
            check_record(BASE, item)
    for ref_name, subdir in (("SOURCE_REFERENCES.json", "reference"),
                             ("ENTRYPOINT_REFERENCES.json", "entrypoint_sources")):
        for item in read(BASE / ref_name)["files"]:
            path = inside(BASE / subdir, item["name"])
            data = path.read_bytes()
            need(len(data) == item["bytes"], "reference length mismatch")
            need(sha(path) == item["sha256"], "reference hash mismatch")
            git_header = ("blob " + str(len(data)) + "\0").encode("ascii")
            need(hashlib.sha1(git_header + data).hexdigest() == item["git_blob_sha"],
                 "reference Git blob mismatch")
    review = read(BASE / "INDEPENDENT_REVIEW.json")
    for item in review["sources"]:
        check_record(BASE, item)
    need(all(value == 0 for value in review["reviewer_executions"].values()),
         "review receipt scope changed")
    result = read(BASE / "run_1/RESULT.json")
    need(result["ok"] is True, "mathematical result not successful")
    for name, field in (("SOURCE_FREEZE.json", "source_freeze_sha256"),
                        ("counterexamples.py", "source_sha256"),
                        ("admission.py", "admission_sha256"),
                        ("run_1/FINITE_CASES.json", "cases_sha256")):
        need(sha(BASE / name) == result[field], "mathematical run binding mismatch")
    for receipt_name, stdout_name, stderr_name in (
        ("RUN_RECEIPT.json", "run_1.stdout.json", "run_1.stderr.txt"),
        ("METRIC_BIAS_RECEIPT.json", "METRIC_BIAS_RESULT.json", "metric_bias.stderr.txt"),
    ):
        receipt = read(BASE / receipt_name)
        need(receipt["returncode"] == 0, "saved run failed")
        need(receipt["stderr_bytes"] == 0, "saved run stderr nonempty")
        for name, stream in ((stdout_name, "stdout"), (stderr_name, "stderr")):
            need(sha(BASE / name) == receipt[stream + "_sha256"], "stream hash mismatch")
            need((BASE / name).stat().st_size == receipt[stream + "_bytes"],
                 "stream length mismatch")
    cli = read(BASE / "cli_checks/RESULT.json")
    need(cli["admission_sha256"] == sha(BASE / "admission.py"), "CLI source mismatch")
    need(len(cli["cases"]) == 4, "CLI coverage changed")
    combinations = set()
    for case in cli["cases"]:
        name = case["mode"] + "_" + case["case"]
        combinations.add((case["mode"], case["case"]))
        need(sha(BASE / case["input"]) == case["input_sha256"], "CLI input mismatch")
        for stream in ("stdout", "stderr"):
            path = BASE / "cli_checks" / (name + "." + stream + ".txt")
            need(sha(path) == case[stream + "_sha256"], "CLI log hash mismatch")
            need(path.stat().st_size == case[stream + "_bytes"], "CLI log size mismatch")
        output = BASE / "cli_checks" / (name + ".result.json")
        if case["case"] == "valid_format":
            need(case["returncode"] == 0 and case["result_created"] is True,
                 "valid CLI fixture failed")
            need(sha(output) == case["result_sha256"], "CLI result mismatch")
        else:
            need(case["case"] == "unknown_cost", "unexpected CLI fixture")
            need(case["returncode"] != 0 and case["result_created"] is False,
                 "unknown cost did not fail closed")
            need(not output.exists(), "rejected input produced output")
    need(combinations == {(mode, case) for mode in ("normal", "optimized")
                          for case in ("valid_format", "unknown_cost")},
         "CLI test combinations incomplete")
    need((BASE / "cli_checks/normal_valid_format.result.json").read_bytes() ==
         (BASE / "cli_checks/optimized_valid_format.result.json").read_bytes(),
         "normal and optimized CLI results differ")
    for field in ("model_calls", "native_calls", "new_scientific_task_samples",
                  "training_steps", "rng_calls"):
        need(result[field] == 0, "mathematical execution scope changed")
    return {
        "schema": "hepta.improver-identifiability.readonly-evidence-check.v1",
        "ok": True,
        "public_files": len(seen),
        "public_manifest_sha256": sha(BASE / "PUBLIC_FILES.json"),
        "source_freeze_sha256": sha(BASE / "SOURCE_FREEZE.json"),
        "cases_sha256": sha(BASE / "run_1/FINITE_CASES.json"),
        "verifier_sha256": sha(Path(__file__)),
        "scope": "Read-only identities and recorded receipt consistency; no rerun, authenticity or mathematical theorem proof.",
        "model_calls": 0,
        "native_calls": 0,
        "new_scientific_task_samples": 0,
    }


if __name__ == "__main__":
    print(json.dumps(verify(), ensure_ascii=False, sort_keys=True, indent=2))
