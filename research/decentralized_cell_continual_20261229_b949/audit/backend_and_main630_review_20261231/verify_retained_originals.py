"""Read retained originals and independently recompute finite stored-value bounds.
No scientific module imports, tests, fits, LPs, model forwards or head readouts.
"""
from datetime import datetime, timezone
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import re
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parent
P = "research/decentralized_cell_continual_20261229_b949"
BASE = ROOT / "source" / P
LIFT = BASE / "theory/backend_perturbation_20261230"
MAIN = Path("/home/agent/hepta-main-63013-audit/source/tools/hcsn/task_margin_edit_20261230_r3")
started = time.monotonic()
utc = datetime.now(timezone.utc).isoformat()

def need(condition, message):
    if not condition:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}

def check_pin(raw, expected):
    got = pin(raw)
    for key in got:
        need(got[key] == expected[key], "identity mismatch: " + key)
    return got

def fraction(record):
    return F(int(record["numerator"]), int(record["denominator"]))

originals = json.loads((ROOT / "ORIGINALS.json").read_bytes())
identities = []
for item in originals:
    raw = (ROOT / "source" / item["path"]).read_bytes()
    need(raw == item["content"].encode(), "local original bytes")
    identity = pin(raw)
    need(identity["git_blob"] == item["sha"], "remote blob")
    identities.append({"path": item["path"], "ref": item["ref"], "group": item["group"], **identity})
freeze_bytes = (LIFT / "SOURCE_FREEZE.json").read_bytes()
freeze = json.loads(freeze_bytes)
execution = json.loads((LIFT / "controls_v1/EXECUTION.json").read_bytes())
for item in freeze["files"]:
    check_pin((LIFT / item["path"]).read_bytes(), item)
expected_source = {r["path"]: r["sha256"] for r in freeze["files"]}
need(execution["source_before"] == execution["source_after"] == expected_source, "source before/after")
need(execution["freeze_sha256"] == execution["freeze_after_sha256"] == pin(freeze_bytes)["sha256"], "freeze")
need(execution["runtime"] == freeze["runtime"], "runtime")
need(execution["runtime_after_sha256"] == freeze["runtime"]["sha256"], "runtime after")
need(execution["returncode"] == 0 and not execution["timed_out"] and execution["accepted"], "terminal")
need(execution["source_commit"] == "b581300f171bf45207348101dbb9b40b80830a53", "source commit")
names = freeze["test_functions"]
need(len(names) == len(set(names)) == 11, "exact control roster")
stderr = (LIFT / "controls_v1/stderr.log").read_bytes()
stdout = (LIFT / "controls_v1/stdout.log").read_bytes()
got_names = re.findall(r"^(test_\w+) \(test_backend_perturbation\.BoundsControls\.\1\) \.\.\. ok$", stderr.decode(), re.M)
need(got_names == names == execution["exact_passed_functions"], "exact named raw successes")
need("Ran 11 tests in 0.142s\n\nOK\n" in stderr.decode(), "raw summary")
need(pin(stderr)["sha256"] == execution["stderr_sha256"], "stderr")
need(pin(stdout)["sha256"] == execution["stdout_sha256"], "stdout")
need(len(stdout) + len(stderr) == execution["output_bytes"] <= 131072, "log lengths")
control = json.loads(stdout)
need(control == execution["control_output"], "saved control output")
need(control["fixed_2x2_closed_form_evaluations"] == 12, "finite algebra count")
need(control["new_model_forwards"] == control["scientific_fits"] == 0, "scope")
index = json.loads((LIFT / "controls_v1/ORIGINAL_INDEX.json").read_bytes())
for item in index["files"]:
    check_pin((LIFT / "controls_v1" / item["name"]).read_bytes(), item)
format_status = json.loads((LIFT / "FORMAT_STATUS.json").read_bytes())
need(format_status["status"] == "NOT_RUN" and not format_status["tests_after_format"], "format status")

report_bytes = (LIFT / "inputs/COMPARISON.original.json").read_bytes()
need(pin(report_bytes)["sha256"] == "43497af057b9e4c7830069c8cfd93d9e585c0e2c33417961689550d5af562fc9", "comparison original")
report = json.loads(report_bytes)
observed = json.loads((LIFT / "controls_v1/OBSERVED_HIDDEN_BOUND.json").read_bytes())
need(observed == control["observed_hidden_bound"], "observed saved values")
need(len(report["batches"]) == 100, "batch coverage")
u = F(1, 2**53)
squared = F()
maximum = F()
changed = 0
for i, row in enumerate(report["batches"]):
    need(row["batch_index"] == i and row["elements"] == 512 * 32, "ordered batches")
    bound = F(row["maximum_absolute_difference"]) / (1 - u)
    squared += row["changed_words"] * bound**2
    maximum = max(maximum, bound)
    changed += row["changed_words"]
need(changed == 642030 == observed["changed_words"], "changed count")
need(fraction(observed["entrywise_absolute_upper"]) == maximum, "entrywise rational")
need(fraction(observed["frobenius_squared_upper"]) == squared, "squared rational")
square_checks = {}
for name, target in [
    ("frobenius_upper", squared),
    ("row_l2_uniform_upper", 32 * maximum**2),
    ("row_l2_rms_upper", squared / 51200),
]:
    upper = fraction(observed[name])
    need(upper**2 >= target, name + " encloses")
    need((upper - F(1, 2**64))**2 < target, name + " preceding grid insufficient")
    square_checks[name] = {"numerator": str(upper.numerator), "denominator": str(upper.denominator),
                           "display_only": float(upper)}
need(not observed["downstream_ridge_or_utility_numeric_bound_available"], "conditional-only")
need(not observed["original_exact_hash_gate_replaced"], "identity gate unchanged")

audit = BASE / "audits/main630_task_conditioning_20261231"
inputs = json.loads((audit / "FIXED_INPUTS.json").read_bytes())
receipt = json.loads((audit / "READ_ONLY_RECEIPT.json").read_bytes())
need(inputs == receipt["files"] and len(inputs) == 16, "main inputs")
for item in inputs:
    check_pin((MAIN / item["path"]).read_bytes(), item)
archive_members = []
for name, record in receipt["archives"].items():
    archive_bytes = (MAIN / "results" / name).read_bytes()
    check_pin(archive_bytes, record["pin"])
    with zipfile.ZipFile(MAIN / "results" / name) as archive:
        need(archive.testzip() is None, "archive CRC")
        need(archive.namelist() == [r["path"] for r in record["members"]], "complete ordered ZIP members")
        for member in record["members"]:
            check_pin(archive.read(member["path"]), member)
            archive_members.append({"archive": name, **member})
        compact = "REACHABILITY_V1.json" if name == "REACHABILITY_V1.zip" else "CONDITIONING_LOCAL_V1.json"
        need(json.loads(archive.read("results/RESULTS.json")) == json.loads((MAIN / "results" / compact).read_bytes()), "compact/archived result")
        if name == "REACHABILITY_V1.zip":
            need(archive.read("results/INDEPENDENT_CHECK.json") == (MAIN / "results/REACHABILITY_CHECK_V1.json").read_bytes(), "original verifier")
need(len(archive_members) == 16, "all archive members")
comparison = receipt["object_comparison"]
need(comparison["upstream_constraints"] == 354 and comparison["robust_original_constraints"] == 332, "distinct constraints")
need(comparison["removed_count"] == len(comparison["removed_indices"]) == 22, "removed old wrong dynamics")
need(receipt["newly_executed"] == {key: 0 for key in receipt["newly_executed"]}, "readonly audit scope")
need(receipt["original_rog_collection_status"]["result_collected"] is False, "old ROG incompleteness retained")
native_plan = json.loads((BASE / "integration_20261231/finite_drift_native/QUALIFICATION_PLAN.json").read_bytes())
native_pins = json.loads((BASE / "integration_20261231/finite_drift_native/SOURCE_PINS.json").read_bytes())
for item in native_pins["files"]:
    check_pin((ROOT / "source" / item["path"]).read_bytes(), item)
need([len(v["tests"]) for v in native_plan["cases"].values()] == [6, 10], "native declared roster")
need(native_plan["native_expected"] == 16 and native_pins["native_tests_executed"] == 0, "native source-only")
out = {
    "schema": "hepta.root.lift-and-main630-retained-review.v1",
    "started_at_utc": utc, "ended_at_utc": datetime.now(timezone.utc).isoformat(),
    "elapsed_seconds": time.monotonic() - started,
    "original_files_verified": len(identities), "identities": identities,
    "backend_control_source": execution["source_commit"],
    "backend_original_passed": len(got_names),
    "backend_original_wrapper_seconds": execution["elapsed_seconds"],
    "backend_fixed_2x2_algebra_evaluations": 12,
    "backend_format_status": format_status["status"],
    "retained_hidden_upper_bounds_independently_reconstructed": square_checks,
    "main630_source_files_verified": len(inputs),
    "main630_zip_members_verified": len(archive_members),
    "native16_source_pins_verified": len(native_pins["files"]),
    "native16_execution_claimed": False,
    "new_model_forwards": 0, "new_lp_calls": 0, "new_head_readout_rows": 0,
    "original_control_batch_rerun": False, "new_scientific_fits": 0,
    "new_rust_tests": 0, "accepted": True,
}
(ROOT / "ROOT_RETAINED_VERIFICATION.json").write_text(json.dumps(out, indent=2) + "\n")
print(json.dumps({k: v for k, v in out.items() if k != "identities"}))

