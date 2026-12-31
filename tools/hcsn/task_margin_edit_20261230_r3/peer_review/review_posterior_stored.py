"""Review archived posterior48 fields using only Python's standard library.

No optimizer, neural model, posterior filter or scientific module is executed.
The review proves stored-row arithmetic and checks preserved execution records.
It does not rerun the ideal-probability reference or establish unseen retention.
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

SCIENCE = "83a71aaa19411041c75cffcec19d756046f53ef1"
ARCHIVE_SHA = "19307dbe9abad7dfecdfb759d32b4a977bc0682eba7f4ef6c414d0bab682309d"
TRAIN_SHA = "7d03df964ae56ff132114e5fba45355f45c3fed0d90791f373cd9bb21486f5c9"
OLD_SHA = "e7a002482412bcfe0174d25d32dae52f4523d4a99126ca61a990e9f13a1d8680"
GAMMA = Fraction(99, 2**53 - 99)
TINY = Fraction(196, 2**1074)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rat(x):
    assert not isinstance(x, bool) and isinstance(x, (int, float)) and math.isfinite(x)
    return Fraction.from_float(float(x))


def outward(x, direction):
    value = float(x)
    if direction * (rat(value) - x) < 0:
        value = math.nextafter(value, math.inf if direction > 0 else -math.inf)
    return value


def array(npz_bytes, name, dtype, shape):
    with zipfile.ZipFile(io.BytesIO(npz_bytes)) as z:
        data = z.read(name + ".npy")
    assert data[:6] == b"\x93NUMPY"
    version = tuple(data[6:8])
    assert version in ((1, 0), (2, 0), (3, 0))
    begin = 10 if version == (1, 0) else 12
    length = struct.unpack("<H" if begin == 10 else "<I", data[8:begin])[0]
    header = ast.literal_eval(data[begin:begin+length].decode())
    assert header == {"descr": dtype, "fortran_order": False, "shape": shape}
    payload = data[begin+length:]
    width = 4 if dtype == "<f4" else 8
    count = math.prod(shape)
    assert len(payload) == width * count
    vals = struct.unpack("<" + ("f" if width == 4 else "d") * count, payload)
    assert all(math.isfinite(v) for v in vals)
    rows = [list(vals[i*shape[1]:(i+1)*shape[1]]) for i in range(shape[0])]
    return rows, payload


def scores(h, field):
    out, errors, labels = [], [], []
    w = [rat(b)-rat(a) for a, b in zip(*field)]
    for row in h:
        x = [rat(v) for v in row]
        s = sum(a*b for a, b in zip(x, w))
        mag = sum(abs(x[j] * rat(field[k][j])) for j in range(48) for k in (0, 1))
        err = GAMMA * mag + TINY
        label = 1 if s > err else -1 if s < -err else None
        if mag == 0:
            label = -1
        assert label is not None
        out.append(s)
        errors.append(err)
        labels.append(label)
    return out, errors, labels


def run(args):
    started = time.perf_counter()
    report = {
        "schema": "hepta.hcsn.posterior48.root-stored-review.v1",
        "execution_id": str(uuid.uuid4()), "utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(), "reviewer_sha256": digest(Path(__file__).read_bytes()),
        "science_commit": SCIENCE, "archive_sha256": ARCHIVE_SHA,
        "new_lp_calls": 0, "new_core_calls": 0, "new_filter_replays": 0,
        "new_exact_probability_replays": 0, "new_seeds": 0,
        "status": "started", "checks": {}, "models": {}
    }
    try:
        raw = args.archive.read_bytes()
        train_bytes, old_bytes = args.train.read_bytes(), args.old.read_bytes()
        assert digest(raw) == ARCHIVE_SHA and len(raw) == 195834
        assert digest(train_bytes) == TRAIN_SHA and digest(old_bytes) == OLD_SHA
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            result_raw = z.read("results/science/RESULTS.json")
            result = json.loads(result_raw)
            independent = json.loads(z.read("results/INDEPENDENT_CHECK.json"))
            execution = json.loads(z.read("results/EXECUTION_IDENTITY.json"))
            fields = z.read("results/science/FIELDS.npz")
            qbytes = z.read("results/science/POSTERIOR.npz")
            assert digest(result_raw) == independent["result_sha256"]
            assert digest(fields) == result["field_archive_sha256"] == independent["field_archive_sha256"]
            assert digest(qbytes) == result["posterior_archive_sha256"] == independent["posterior_archive_sha256"]
            assert result["source_commit"] == execution["source_commit"] == SCIENCE
            assert result["execution_id"] == execution["science_execution_id"] == independent["science_execution_id"]
            assert result["status"] == execution["status"] == independent["status"] == "completed"
            assert execution["science_exit_code"] == execution["independent_check_exit_code"] == 0
            assert result["actual_lp_call_attempts"] == execution["last_persisted_lp_calls"] == 2
            assert independent["lp_calls"] == independent["floating_bank_replays"] == 0
            assert result["core_forward_calls"] == result["new_seeds"] == 0
            assert not result["decoded_calibration_or_heldout"]
            assert not z.read("results/science.stderr") and not z.read("results/check.stderr")
            for name, sha in result["source_sha256"].items():
                path = "tools/hcsn/task_margin_edit_20261230_r3/" + name
                assert digest(z.read("sources/" + path)) == sha == execution["source_sha256"][path]
            for name in ("science_resources.json", "check_resources.json"):
                limits = json.loads(z.read("results/" + name))
                assert limits["cpu_affinity_count"] == 1
                assert limits["address_space_limit_bytes"] == [1073741824, 1073741824]
        report["checks"]["archive_sources_execution_and_saved_resource_records"] = True
        with zipfile.ZipFile(io.BytesIO(train_bytes)) as z:
            train_raw = z.read("results/TRAIN_EPISODES.jsonl.gz")
            rows = [json.loads(line) for line in gzip.decompress(train_raw).splitlines()]
            original_fields = z.read("results/FIELDS.npz")
        with zipfile.ZipFile(io.BytesIO(old_bytes)) as z:
            old = json.loads(z.read("results/RESULTS.json"))
            old_fields = z.read("results/FIELDS.npz")
        assert digest(train_raw) == result["training_member_sha256"]
        assert len(rows) == len({r["row_id"] for r in rows}) == 384
        assert all(r["split"] == "train" for r in rows)
        q, _ = array(qbytes, "joint", "<f8", (384, 24))
        assert all(0 <= v <= 1 for row in q for v in row)
        assert max(abs(sum(rat(v) for v in row)-1) for row in q) < Fraction(1, 10**12)
        report["checks"]["fixed_train_and_saved_probability_coordinates"] = True

        for name in ("hcsn", "ewma"):
            saved, previous = result["probes"][name], old["probes"][name]
            prior, prior_raw = array(fields, name+"_prior", "<f4", (2, 48))
            candidate, candidate_raw = array(fields, name+"_posterior_probe", "<f4", (2, 48))
            prior24, bytes24 = array(original_fields, name+"_prior", "<f4", (2, 24))
            prior24_again, bytes24_again = array(old_fields, name+"_prior", "<f4", (2, 24))
            assert bytes24 == bytes24_again and prior24 == prior24_again
            assert prior == [r + [0.0]*24 for r in prior24]
            assert digest(candidate_raw) == saved["stored_field_sha256"]
            assert all(rat(a)+rat(b) == 0 for a, b in zip(*candidate))
            h = [r["features"][name]+qi for r, qi in zip(rows, q)]
            rms = [rat(v) for v in saved["rms"]]
            assert len(rms) == 48 and min(rms) > 0
            assert saved["rms"][:24] == previous["rms"]
            ids, signs, margins = saved["old_constraint_row_indices"], saved["constraint_signs"], saved["required_margins"]
            assert ids == previous["constraint_row_indices"]
            assert saved["old_constraint_row_ids"] == previous["constraint_row_ids"] == [rows[i]["row_id"] for i in ids]
            for key in ("constraint_signs", "constraint_roles", "required_margins", "selected_target_row_indices", "selected_seeds"):
                assert saved[key] == previous[key]
            assert len(ids) == len(set(ids)) == len(signs) == len(margins) == 354
            assert Counter(saved["constraint_roles"]) == Counter(selected_static_truth=8, correct_static_old_sign=90, dynamic_old_sign=256)
            assert saved["admission_budget"] == 4 and saved["margin_buffer"] == 1.1
            assert len(saved["solver_inequality_marginals"]) == 450
            for j in range(48):
                w = saved["normalized_coefficients"][j] / saved["rms"][j]
                assert candidate_raw[4*j:4*j+4] == struct.pack("<f", -.5*w)
                assert candidate_raw[4*(48+j):4*(49+j)] == struct.pack("<f", .5*w)
            s0, _, labels0 = scores(h, prior)
            s, err, labels = scores(h, candidate)
            weights0 = [rat(b)-rat(a) for a, b in zip(*prior)]
            weights = [rat(b)-rat(a) for a, b in zip(*candidate)]
            cost = sum(rms[j]*abs(weights[j]-weights0[j]) for j in range(48))
            lower = [sign*s[i]-err[i] for i, sign in zip(ids, signs)]
            excess = [lo-rat(m) for lo, m in zip(lower, margins)]
            check = saved["stored_check"]
            assert cost < 4 and min(excess) > 0 and check["accepted"]
            assert check["stored_rms_coordinate_l1_update"] == outward(cost, 1)
            assert check["minimum_certified_signed_margin"] == outward(min(lower), -1)
            assert check["minimum_certified_excess"] == outward(min(excess), -1)
            assert cost == Fraction(independent["checks"][name]["stored_cost_exact"])

            witness = saved["exact_required_margin_dual"]
            lam0 = [rat(v) for v in witness["unscaled_nonnegative_multipliers"]]
            assert len(lam0) == 354 and min(lam0) >= 0
            assert all(v == max(-rat(raw_mu), Fraction(0)) for v, raw_mu in zip(lam0, saved["solver_inequality_marginals"]))
            projection = [sum(lam*sign*rat(h[i][j]) for lam, sign, i in zip(lam0, signs, ids)) for j in range(48)]
            scale = max([Fraction(1)]+[abs(v)/r for v, r in zip(projection, rms)])
            assert scale == Fraction(witness["normalization_exact"])
            assert all(abs(v/scale) <= r for v, r in zip(projection, rms))
            dual = sum(lam/scale*(rat(mu)-sign*s0[i]) for lam, mu, sign, i in zip(lam0, margins, signs, ids))
            assert dual == Fraction(witness["lower_bound_exact"]) == Fraction(independent["checks"][name]["exact_dual_lower_bound"])
            assert witness["lower_bound_rounded_down"] == outward(dual, -1)

            static = [i for i, r in enumerate(rows) if r["kind"] == "static"]
            dynamic = [i for i, r in enumerate(rows) if r["kind"] != "static"]
            before = sum(labels0[i] == rows[i]["label"] for i in static)
            after = sum(labels[i] == rows[i]["label"] for i in static)
            assert len(static) == 128 and len(dynamic) == 256
            assert before == 90 and after == 114
            assert all(labels[i] == rows[i]["label"] for i in saved["selected_target_row_indices"])
            assert all(labels[i] == rows[i]["label"] for i in static if labels0[i] == rows[i]["label"])
            assert all(labels[i] == labels0[i] for i in dynamic)
            report["models"][name] = {
                "stored_cost_exact": str(cost), "stored_cost_upper": outward(cost, 1),
                "weak_margin_dual_exact": str(dual), "weak_margin_dual_lower": outward(dual, -1),
                "minimum_margin_excess_lower": outward(min(excess), -1),
                "stored_field_sha256": digest(candidate_raw), "rows": 354,
                "actual_f32_under_budget_four": True, "all_stored_margins_with_roundoff": True,
                "all_48_dual_constraints": True, "static_before": before, "static_after": after,
                "selected_errors_after": 0, "static_old_correct_losses": 0, "dynamic_old_sign_changes": 0,
                "candidate_matches_saved_normalized_coefficients": True
            }
        report["checks"]["both_actual_fields_all_constraints_and_duals"] = True
        report["status"] = "completed"
        report["all_checks_passed"] = all(report["checks"].values())
        report["scope"] = (
            "Archived TRAIN, q rows and F32 fields only. Exact rational arithmetic validates the "
            "saved-row acceptance and duals. No posterior-filter replay, no new optimization, "
            "no ideal-probability recalculation and no unseen-data or full-neural-chain theorem.")
    except Exception as exc:
        report.update(status="failed", all_checks_passed=False,
                      failure={"type": type(exc).__name__, "message": str(exc)})
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter() - started
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
    print(json.dumps(report, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for option in ("archive", "train", "old", "output"):
        parser.add_argument("--"+option, type=Path, required=True)
    run(parser.parse_args())

