"""Read-only dyadic review of saved belief25 results; Python standard library only.

No optimizer, neural core, Bayes filter, or archived Python source is imported
or executed. NPY/NPZ are decoded as bounded little-endian F32 numeric data.
"""
import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import struct
import time
import uuid
import zipfile

REVIEWED_COMMIT = "d356a5e2f821c57d9fafcd925b7c9d5dc9f99244"
SCIENCE_COMMIT = "285f79710d6ed52b0ee62b9026c35ff61e470a9a"
MODULE = Path("tools/hcsn/task_margin_edit_20261230_r3")
TRAIN = Path("tools/hcsn/task_edit_20261230_r2/results/TASK_EDIT_RESULTS.zip")
IDENTITIES = {
    "science": "38b42e729a0da642cbdfcc2caedb637480bd4aee8ed02f2f4c5dc7e3339a76f7",
    "preparation": "6e5dca4c0b8d76fad6127e1ff9822f3bf7030ae853bea6117c281b6eb5c6250d",
    "train": "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9",
    "old24": "e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680",
}
GAMMA = Fraction(53, 2**53 - 53)
TINY = Fraction(104, 2**1074)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def exact(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Only saved finite JSON numbers are admitted")
    if not math.isfinite(value):
        raise ValueError("Nonfinite saved value")
    return Fraction.from_float(float(value))


def outward(value, side):
    value = Fraction(value)
    answer = float(value)
    if (side < 0 and exact(answer) > value) or (side > 0 and exact(answer) < value):
        answer = math.nextafter(answer, -math.inf if side < 0 else math.inf)
    return answer


def npy32(data, width):
    if data[:6] != b"\x93NUMPY":
        raise ValueError("Missing NPY magic")
    version = tuple(data[6:8])
    if version == (1, 0):
        length, begin = struct.unpack("<H", data[8:10])[0], 10
    elif version in ((2, 0), (3, 0)):
        length, begin = struct.unpack("<I", data[8:12])[0], 12
    else:
        raise ValueError("Unsupported numeric NPY version")
    header = ast.literal_eval(data[begin:begin+length].decode("utf-8"))
    if header != {"descr": "<f4", "fortran_order": False, "shape": (2, width)}:
        raise ValueError("Only the declared centered F32 matrix is admitted")
    payload = data[begin+length:]
    if len(payload) != 8 * width:
        raise ValueError("Unexpected NPY payload length")
    values = list(struct.unpack("<" + "f" * (2 * width), payload))
    if not all(math.isfinite(v) for v in values):
        raise ValueError("Nonfinite F32 field")
    rows = [values[:width], values[width:]]
    if any(exact(x) + exact(y) != 0 for x, y in zip(*rows)):
        raise ValueError("Field is not exactly centered")
    return rows, payload


def field(npz, name, width):
    with zipfile.ZipFile(io.BytesIO(npz)) as archive:
        return npy32(archive.read(name + ".npy"), width)


def score_bounds(features, stored):
    weights = [exact(b) - exact(a) for a, b in zip(*stored)]
    exact_scores, errors, labels = [], [], []
    for row in features:
        h = [exact(v) for v in row]
        score = sum(x * w for x, w in zip(h, weights))
        magnitude = sum(abs(h[j] * exact(stored[k][j])) for j in range(25) for k in (0, 1))
        error = GAMMA * magnitude + TINY
        label = 1 if score > error else -1 if score < -error else None
        if magnitude == 0:
            label = -1
        exact_scores.append(score)
        errors.append(error)
        labels.append(label)
    return exact_scores, errors, labels


def review_model(name, rows, old, saved, original_prior, old_prior, new_fields, previous_check):
    prior24, prior24_bytes = field(original_prior, name + "_prior", 24)
    other24, other24_bytes = field(old_prior, name + "_prior", 24)
    prior, prior_bytes = field(new_fields, name + "_prior", 25)
    candidate, candidate_bytes = field(new_fields, name + "_belief_probe", 25)
    assert prior24_bytes == other24_bytes
    assert prior == [prior24[0] + [0.], prior24[1] + [0.]]
    assert sha(candidate_bytes) == saved["stored_field_sha256"]
    h = [r["features"][name] + [r["scores"]["unknown_bayes"]] for r in rows]
    assert all(len(row) == 25 and all(math.isfinite(v) and abs(v) <= 1 + 2e-12 for v in row) for row in h)
    assert saved["rms"][:24] == old["rms"]
    scales = [exact(v) for v in saved["rms"]]
    assert len(scales) == 25 and min(scales) > 0
    assert saved["stored_belief_column_rms"] == saved["rms"][24]
    rms_square = sum(exact(row[24])**2 for row in h) / len(h)
    assert rms_square > exact(1e-12)
    unit = Fraction(1, 2**53)
    mean_gamma = 386 * unit / (1 - 386 * unit)
    assert ((1 - mean_gamma) * (1 - unit)**2 * rms_square
            <= scales[-1]**2 <= (1 + mean_gamma) * (1 + unit)**2 * rms_square)

    ids = saved["old_constraint_row_indices"]
    signs, required = saved["constraint_signs"], saved["required_margins"]
    roles = saved["constraint_roles"]
    assert ids == old["constraint_row_indices"]
    assert saved["old_constraint_row_ids"] == old["constraint_row_ids"] == [rows[i]["row_id"] for i in ids]
    for key in ("constraint_signs", "constraint_roles", "required_margins", "selected_target_row_indices", "selected_seeds"):
        assert saved[key] == old[key]
    assert saved["selected_seeds"] == [12010000, 12010004, 12010007, 12010010]
    assert len(ids) == len(set(ids)) == len(signs) == len(required) == 354
    assert all(s in (-1, 1) for s in signs) and all(exact(v) > 0 for v in required)
    assert Counter(roles) == Counter(selected_static_truth=8, correct_static_old_sign=90, dynamic_old_sign=256)
    assert saved["admission_budget"] == 4 and saved["margin_buffer"] == 1.1

    beta = saved["normalized_coefficients"]
    for j in range(25):
        raw = float(beta[j]) / float(saved["rms"][j])
        assert candidate_bytes[4*j:4*(j+1)] == struct.pack("<f", -.5 * raw)
        begin = 4 * (25 + j)
        assert candidate_bytes[begin:begin+4] == struct.pack("<f", .5 * raw)

    old_scores, old_errors, old_labels = score_bounds(h, prior)
    scores, errors, labels = score_bounds(h, candidate)
    assert all(value is not None for value in old_labels)
    assert all(value is not None for value in labels)
    target_ids = saved["selected_target_row_indices"]
    assert target_ids == [i for i, row in enumerate(rows) if row["kind"] == "static" and row["seed"] in saved["selected_seeds"]]
    assert all(old_labels[i] != rows[i]["label"] for i in target_ids)
    role_check = []
    for i, sign, role in zip(ids, signs, roles):
        expected = rows[i]["label"] if role == "selected_static_truth" else old_labels[i]
        role_check.append(sign == expected)
        if role == "correct_static_old_sign":
            assert rows[i]["kind"] == "static" and old_labels[i] == rows[i]["label"]
        if role == "dynamic_old_sign":
            assert rows[i]["kind"] != "static"
    assert all(role_check)

    w = [exact(candidate[1][j]) - exact(candidate[0][j]) for j in range(25)]
    w0 = [exact(prior[1][j]) - exact(prior[0][j]) for j in range(25)]
    cost = sum(scales[j] * abs(w[j] - w0[j]) for j in range(25))
    lower = [sign * scores[i] - errors[i] for i, sign in zip(ids, signs)]
    excess = [lo - exact(mu) for lo, mu in zip(lower, required)]
    assert min(excess) > 0
    stored = saved["stored_check"]
    assert stored["protected_rows"] == 354 and not stored["failed_margin_rows"]
    assert stored["exact_stored_margin_pass"] and not stored["stored_metric_budget_pass"] and not stored["accepted"]
    assert cost > 4 and Fraction(previous_check["stored_cost_exact"]) == cost
    assert stored["stored_rms_coordinate_l1_update"] == outward(cost, 1)
    assert stored["minimum_certified_signed_margin"] == outward(min(lower), -1)
    assert stored["minimum_certified_excess"] == outward(min(excess), -1)
    maximum_error = max(errors[i] for i in ids)
    assert stored["maximum_readout_evaluation_error_bound"] == outward(maximum_error, 1)

    witness = saved["exact_required_margin_dual"]
    raw_lam = [exact(v) for v in witness["unscaled_nonnegative_multipliers"]]
    assert len(raw_lam) == 354 and min(raw_lam) >= 0
    a = [[sign * exact(v) for v in h[i]] for i, sign in zip(ids, signs)]
    raw_projection = [sum(row[j] * value for row, value in zip(a, raw_lam)) for j in range(25)]
    factor = max([Fraction(1)] + [abs(v) / s for v, s in zip(raw_projection, scales)])
    assert factor == Fraction(witness["normalization_exact"])
    lam = [value / factor for value in raw_lam]
    projection = [value / factor for value in raw_projection]
    assert min(lam) >= 0 and all(abs(value) <= scale for value, scale in zip(projection, scales))
    original_rhs = [exact(mu) - sum(v * p for v, p in zip(row, w0)) for row, mu in zip(a, required)]
    bound = sum(value * rhs for value, rhs in zip(lam, original_rhs))
    assert bound == Fraction(witness["lower_bound_exact"]) == Fraction(previous_check["exact_dual_lower_bound"])
    assert bound > 4 and witness["required_margin_budget_four_infeasible_proved"]
    assert witness["lower_bound_rounded_down"] == outward(bound, -1)
    assert not saved["mathematical_infeasibility_from_solver_status_claimed"]

    static = [i for i, r in enumerate(rows) if r["kind"] == "static"]
    dynamic = [i for i, r in enumerate(rows) if r["kind"] != "static"]
    correct = [i for i in static if old_labels[i] == rows[i]["label"]]
    counts = {
        "static_correct_before": sum(old_labels[i] == rows[i]["label"] for i in static),
        "static_correct_after": sum(labels[i] == rows[i]["label"] for i in static),
        "selected_target_errors": sum(labels[i] != rows[i]["label"] for i in target_ids),
        "lost_original_correct_static": sum(labels[i] != rows[i]["label"] for i in correct),
        "changed_dynamic_old_predictions": sum(labels[i] != old_labels[i] for i in dynamic),
    }
    assert len(static) == 128 and len(dynamic) == 256 and len(correct) == 90
    for key in ("selected_target_errors", "lost_original_correct_static", "changed_dynamic_old_predictions"):
        assert counts[key] == saved[key] == 0
    assert counts["static_correct_before"] / 128 == saved["static_accuracy_before"]
    assert counts["static_correct_after"] / 128 == saved["static_accuracy_after"]
    belief_failures = Counter(role for i, sign, mu, role in zip(ids, signs, required, roles)
                              if sign * exact(h[i][24]) < exact(mu))
    assert belief_failures == Counter(selected_static_truth=2, correct_static_old_sign=2, dynamic_old_sign=12)
    assert sum(belief_failures.values()) == saved["belief_alone_failed_constraints"] == 16
    return {
        "checks": {
            "old_rows_prior_scales_and_targets_preserved": True,
            "stored_f32_materialization_matches_saved_beta": True,
            "all_354_weak_margins_proved_with_roundoff_allowance": True,
            "all_384_old_and_new_prediction_signs_roundoff_robust": True,
            "actual_f32_cost_exact_and_budget_rejected": True,
            "all_25_normalized_dual_constraints_exactly_satisfied": True,
            "original_weak_rhs_dual_bound_exact_and_above_four": True,
            "old_prediction_protection_and_accuracy_counts_match": True,
            "belief_alone_sixteen_failures_preserved": True,
        },
        "constraint_roles": dict(Counter(roles)), "belief_failures_by_role": dict(belief_failures),
        "field_data_sha256": sha(candidate_bytes), "stored_cost_exact": str(cost),
        "stored_cost_upper": outward(cost, 1), "dual_lower_bound_exact": str(bound),
        "dual_lower_bound_down": outward(bound, -1), "dual_gap_above_budget_exact": str(bound - 4),
        "normalization_exact": str(factor), "positive_dual_support": sum(v > 0 for v in lam),
        "dual_max_coordinate_ratio_exact": str(max(abs(v) / s for v, s in zip(projection, scales))),
        "minimum_margin_excess_down": outward(min(excess), -1),
        "maximum_readout_error_upper": outward(maximum_error, 1),
        "rms_b": saved["rms"][-1],
        "rms_b_square_relative_discrepancy_upper": outward(abs(scales[-1]**2/rms_square - 1), 1),
        "rms_scope": "Actual saved F64 scale is the metric; definition checked within a conservative binary64 summation/sqrt bound.",
        "prediction_counts": counts, "accepted_under_budget_four": False,
        "scope": "Exact saved rows and F32 field; no historical BLAS vector was replayed or claimed."
    }


def run(repository, output):
    started = time.perf_counter()
    root = repository / MODULE
    paths = {"science": root/"results/BELIEF_REACHABILITY_V1.zip",
             "preparation": root/"results/BELIEF_REACHABILITY_PREPARATION_V1.zip",
             "train": repository/TRAIN, "old24": root/"results/REACHABILITY_V1.zip"}
    inputs = {name: path.read_bytes() for name, path in paths.items()}
    assert {name: sha(data) for name, data in inputs.items()} == IDENTITIES
    public = json.loads((root/"results/BELIEF_REACHABILITY_V1.json").read_bytes())
    binding = json.loads((root/"results/BELIEF_REACHABILITY_EXECUTION_V1.json").read_bytes())
    independent = json.loads((root/"results/BELIEF_REACHABILITY_INDEPENDENT_V1.json").read_bytes())
    report = {
        "schema": "hepta.hcsn.belief25.stdlib-dyadic-review.v1",
        "execution_id": str(uuid.uuid4()), "utc": datetime.now(timezone.utc).isoformat(),
        "reviewed_commit": REVIEWED_COMMIT, "science_commit": SCIENCE_COMMIT,
        "reviewer_sha256": sha(Path(__file__).read_bytes()), "python": platform.python_version(),
        "new_lp_calls": 0, "new_core_calls": 0, "new_filter_replays": 0,
        "new_seeds": 0, "imported_numpy_scipy_or_archived_scientific_modules": False,
        "input_archive_sha256": IDENTITIES, "checks": {}, "models": {},
        "status": "started"
    }
    try:
        with zipfile.ZipFile(io.BytesIO(inputs["science"])) as science, \
             zipfile.ZipFile(io.BytesIO(inputs["preparation"])) as prep:
            for archive, record in ((science, binding["artifact"]), (prep, binding["preparation_archive"])):
                assert set(archive.namelist()) == set(record["members"])
                for name, identity in record["members"].items():
                    raw = archive.read(name)
                    assert sha(raw) == identity["sha256"] and len(raw) == identity["bytes"]
            result_raw = science.read("results/science/RESULTS.json")
            result = json.loads(result_raw)
            fields = science.read("results/science/FIELDS.npz")
            execution = json.loads(science.read("results/EXECUTION_IDENTITY.json"))
            assert result == public == json.loads(science.read("results/science.stdout"))
            assert independent == json.loads(science.read("results/INDEPENDENT_CHECK.json"))
            assert sha(result_raw) == independent["result_sha256"]
            assert sha(fields) == result["field_archive_sha256"] == independent["field_archive_sha256"]
            assert execution["status"] == result["status"] == "completed"
            assert execution["science_exit_code"] == execution["independent_check_exit_code"] == 0
            assert result["source_commit"] == execution["source_commit"] == SCIENCE_COMMIT
            assert result["execution_id"] == execution["science_execution_id"] == independent["science_execution_id"]
            assert binding["actual_science_execution_id"] == result["execution_id"]
            assert not science.read("results/science.stderr") and not science.read("results/check.stderr")
            for name, digest in result["source_sha256"].items():
                raw = science.read("sources/" + str(MODULE/name))
                assert sha(raw) == digest == binding["scientific_source_sha256"][str(MODULE/name)]
                assert (root/name).read_bytes() == raw
            code = science.read("sources/" + str(MODULE/"belief_reachability.py")).decode()
            tree = ast.parse(code)
            calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                     and isinstance(node.func, ast.Name) and node.func.id == "linprog"]
            assert len(calls) == 1
            main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "main")
            ordered = [node for node in ast.walk(main) if isinstance(node, ast.For)
                       and isinstance(node.target, ast.Name) and node.target.id == "name"
                       and isinstance(node.iter, ast.Tuple)]
            assert len(ordered) == 1 and ast.literal_eval(ordered[0].iter) == ("hcsn", "ewma")
            assert list(result["probes"]) == ["hcsn", "ewma"]
            assert all(p["lp_call_attempts"] == 1 and p["solver_status"] == 0 and p["solver_success"]
                       for p in result["probes"].values())
            assert result["actual_lp_call_attempts"] == execution["actual_lp_calls"] == binding["actual_lp_calls"] == 2
            assert independent["lp_calls"] == 0
            assert all(result[k] == 0 for k in ("core_forward_calls", "new_seeds", "bayes_filter_replays"))
            assert not result["decoded_calibration_or_heldout"] and result["old_test_is_observed_design_context"]
            report["checks"]["archive_members_sources_execution_and_two_lp_accounting"] = True

            preparation = json.loads(prep.read("PREPARATION_EVENTS.json"))
            assert preparation == binding["preparation_attempts"] and len(preparation) == 3
            assert all(p["actual_lp_calls"] == 0 for p in preparation)
            assert preparation[0]["error_code"] == "COLAB_SOURCE_LIMIT_EXCEEDED"
            assert preparation[1]["error_code"] == "COLAB_RUNTIME_NOT_TASK_OWNED"
            assert preparation[1]["provider_terminal_state"] == "not_dispatched"
            assert preparation[1]["kernel_submit_attempts"] == preparation[1]["runtime_submit_attempts"] == 0
            assert preparation[1]["reservation_disposition"] == "released_not_dispatched"
            failed = json.loads(prep.read("rog_v1/results/EXECUTION_IDENTITY.json"))
            assert failed["status"] == "failed" and "science_exit_code" not in failed
            protocol_path = "rog_v1/sources/" + str(MODULE/"BELIEF_REACHABILITY_PROTOCOL_ZH.md")
            assert sha(prep.read(protocol_path)) == preparation[2]["observed_protocol_sha256"]
            assert preparation[2]["observed_protocol_sha256"] != preparation[2]["expected_protocol_sha256"]
            runner = prep.read("rog_v1/orchestration/runner.py").decode()
            lines = runner.splitlines()
            assert "SOURCE_HASHES[relative]" in lines[35] and lines[35].lstrip().startswith("assert ")
            assert runner.index("SOURCE_HASHES[relative]", runner.index("try:")) < runner.index("urllib.request.urlopen")
            assert runner.index("urllib.request.urlopen") < runner.index("science=subprocess.run")
            failure_trace = prep.read("rog_v1/results/wrapper_exception.log").decode()
            assert "line 36" in failure_trace and "AssertionError" in failure_trace
            privacy = json.loads(prep.read("PRIVACY_MANIFEST.json"))
            assert privacy["redactions"] == binding["preparation_archive"]["redactions"]
            report["checks"]["zero_lp_preparation_failures_preserved"] = True
            report["preparation"] = {
                "events": preparation, "source_sha_failure_before_input_download_and_science": True,
                "public_redaction_manifest_hashes_checked": True,
                "scope": "Archived records/source checked; no fresh service-state query or unarchived original redaction bytes."
            }
        with zipfile.ZipFile(io.BytesIO(inputs["train"])) as train:
            train_raw = train.read("results/TRAIN_EPISODES.jsonl.gz")
            original_prior = train.read("results/FIELDS.npz")
            rows = [json.loads(line) for line in gzip.decompress(train_raw).splitlines()]
        with zipfile.ZipFile(io.BytesIO(inputs["old24"])) as old_archive:
            old_raw = old_archive.read("results/RESULTS.json")
            old = json.loads(old_raw)
            old_fields = old_archive.read("results/FIELDS.npz")
        assert sha(train_raw) == result["training_member_sha256"]
        assert sha(old_raw) == result["old_reachability_result_sha256"]
        assert sha(old_fields) == old["field_archive_sha256"]
        assert len(rows) == 384 and all(row["split"] == "train" for row in rows)
        assert len({row["row_id"] for row in rows}) == 384
        for name in ("hcsn", "ewma"):
            report["models"][name] = review_model(name, rows, old["probes"][name], result["probes"][name],
                original_prior, old_fields, fields, independent["checks"][name])
        report["checks"]["both_exact_weak_dual_lower_bounds_exceed_four"] = all(
            Fraction(row["dual_lower_bound_exact"]) > 4 for row in report["models"].values())
        report["checks"]["both_actual_f32_fields_meet_margins_but_fail_budget"] = all(
            row["checks"]["all_354_weak_margins_proved_with_roundoff_allowance"]
            and Fraction(row["stored_cost_exact"]) > 4 and not row["accepted_under_budget_four"]
            for row in report["models"].values())
        report["checks"]["all_model_arithmetic_checks"] = all(
            all(row["checks"].values()) for row in report["models"].values())
        report["historical_lp_accounting"] = {
            "science": 2, "archived_independent_check": 0, "preparation_attempts": [0, 0, 0],
            "this_review": 0, "basis": "Frozen one-call-site/two-probe source and matching archived outcomes; not new solver instrumentation."
        }
        report["scope"] = (
            "The extra belief column expands the representation. The 24-coordinate proof remains valid "
            "on the submodel with added weight zero. New exact duals prove budget-four infeasibility "
            "for these 25-coordinate saved TRAIN constraints, not universal neural impossibility.")
        report["status"] = "completed"
        report["all_checks_passed"] = all(report["checks"].values())
    except Exception as error:
        report.update(status="failed", all_checks_passed=False,
                      failure={"type": type(error).__name__, "message": str(error)})
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter() - started
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("x", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
    print(json.dumps(report, ensure_ascii=False, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(args.repository.resolve(), args.output.resolve())

