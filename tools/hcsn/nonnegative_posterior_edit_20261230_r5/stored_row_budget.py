"""All fixed one-row budget bounds from saved TRAIN arrays; no solver calls."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import platform
import struct
import sys
import time
import uuid
import zipfile

READER_SHA = "763a68935b532edbb9b60203dcdfed06de4a4101f96c1d47c8c74fb4aecd20c2"
ORIGINAL_SCIENTIFIC_SOURCE = "a0f26b0d7d3348697b6d3c2f37f0d4451416f6e7"


def reader():
    path = Path(__file__).with_name("stored_row_obstruction.py")
    if hashlib.sha256(path.read_bytes()).hexdigest() != READER_SHA:
        raise ValueError("The frozen ordinary-array reader changed")
    spec = importlib.util.spec_from_file_location("frozen_stored_row_reader", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lower_float(value):
    try:
        out = float(value)
    except OverflowError:
        return None
    if not math.isfinite(out):
        return None
    return math.nextafter(out, -math.inf) if Fraction.from_float(out) > value else out


def analyze(training_archive, fit_archive, output_directory, source_commit):
    if sys.flags.optimize or len(source_commit) != 40 or any(v not in "0123456789abcdef" for v in source_commit):
        raise ValueError("Assertions and a full source commit are required")
    started = time.perf_counter()
    output = Path(output_directory)
    output.mkdir(parents=True, exist_ok=False)
    C = reader()
    train_raw = C.checked(Path(training_archive).read_bytes(), C.TRAIN_SHA)
    fit_raw = C.checked(Path(fit_archive).read_bytes(), C.FIT_SHA)
    with zipfile.ZipFile(io.BytesIO(train_raw)) as archive:
        rows_raw = C.checked(archive.read("results/TRAIN_EPISODES.jsonl.gz"), C.TRAIN_MEMBER_SHA)
        base_fields = archive.read("results/FIELDS.npz")
    rows = [json.loads(line) for line in gzip.decompress(rows_raw).splitlines()]
    assert len(rows) == 384 and all(row["split"] == "train" for row in rows)
    with zipfile.ZipFile(io.BytesIO(fit_raw)) as archive:
        plan_raw = C.checked(archive.read("results/science/RESULTS.json"), C.RESULT_SHA)
        old = json.loads(plan_raw)
        q_raw = C.checked(archive.read("results/science/POSTERIOR.npz"), C.Q_SHA)
        fields = C.checked(archive.read("results/science/FIELDS.npz"), C.FIELDS_SHA)
    assert old["status"] == "completed"
    joint, _ = C.npy(q_raw, "joint", "<f8", (384, 24))
    assert all(0 <= v <= 1 for v in joint)
    f = Fraction.from_float
    summary = dict(schema="hepta.hcsn.stored-row-budget.v1", execution_id=str(uuid.uuid4()),
        utc=datetime.now(timezone.utc).isoformat(), python=platform.python_version(),
        source_commit=source_commit, source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        reader_sha256=READER_SHA, original_scientific_source=ORIGINAL_SCIENTIFIC_SOURCE,
        original_unknown_request=C.ORIGINAL_REQUEST, original_request_lp_calls=None,
        input_sha256=dict(training=C.TRAIN_SHA, fit=C.FIT_SHA, train_member=C.TRAIN_MEMBER_SHA,
            plan=C.RESULT_SHA, q=C.Q_SHA, fields=C.FIELDS_SHA),
        lp_calls=0, numerical_optimizer_calls=0, core_forward_calls=0, filter_calls=0,
        new_seeds=0, decoded_validation=False, candidate_fields_created=0,
        rms_recomputed=False, original_constraints_changed=False,
        row_formula_evaluations=0, pair_or_combination_searches=0, admission_budget_exact="4",
        representations={})
    all_rows = []
    shared_q_scales = None
    for name in ("hcsn", "ewma"):
        parent, parent_body = C.npy(fields, name+"_prior", "<f4", (2, 48))
        _, base_body = C.npy(base_fields, name+"_prior", "<f4", (2, 24))
        assert parent_body[:96]+parent_body[192:288] == base_body
        assert all(parent[48*k+j] == 0 for k in range(2) for j in range(24, 48))
        assert all(parent[j] == -parent[48+j] for j in range(48))
        plan = old["probes"][name]
        ids, signs, margins = plan["old_constraint_row_indices"], plan["constraint_signs"], plan["required_margins"]
        roles, scales = plan["constraint_roles"], plan["rms"]
        assert len(ids) == len(signs) == len(margins) == len(roles) == 354 and len(set(ids)) == 354
        assert all(type(i) is int and 0 <= i < 384 for i in ids)
        assert all(type(s) is int and s in (-1, 1) for s in signs)
        assert [rows[i]["row_id"] for i in ids] == plan["old_constraint_row_ids"]
        assert len(scales) == 48 and all(math.isfinite(v) and v > 0 for v in scales)
        q_scale_bytes = struct.pack("<24d", *scales[24:])
        if shared_q_scales is None: shared_q_scales = q_scale_bytes
        assert q_scale_bytes == shared_q_scales
        costs = [f(float(scales[24+2*j]))+f(float(scales[25+2*j])) for j in range(12)]
        weights = [f(parent[48+j])-f(parent[j]) for j in range(24)]
        current = []
        max_bound, maximum_row = Fraction(0), None
        for k, (index, sign, mu, role) in enumerate(zip(ids, signs, margins, roles)):
            assert math.isfinite(mu) and mu > 0
            row = rows[index]
            h = [float(v) for v in row["features"][name]]
            assert len(h) == 24 and all(math.isfinite(v) and abs(v) <= 1+2e-12 for v in h)
            q = joint[index*24:(index+1)*24]
            a = [sign*(f(q[2*j])-f(q[2*j+1])) for j in range(12)]
            fixed = sum((f(v)*w for v, w in zip(h, weights)), Fraction(0))
            rhs = f(float(mu))-sign*fixed
            ratios = [v/c for v, c in zip(a, costs)]
            cap = max([Fraction(0)]+ratios)
            item = dict(representation=name, constraint_index=k, training_row_index=index,
                row_id=row["row_id"], seed=row["seed"], mirror=row["mirror"], kind=row["kind"],
                constraint_role=role, required_sign=sign, true_label=row["label"],
                required_weak_margin_exact=str(f(float(mu))), parent_score_exact=str(fixed),
                rhs_exact=str(rhs), projection_exact=[str(v) for v in a],
                efficiency_ratio_exact=[str(v) for v in ratios], efficiency_cap_exact=str(cap),
                budget_four_rhs_cap_exact=str(4*cap), positive_rhs=rhs>0)
            if cap == 0:
                impossible = rhs > 0
                assert all(v <= 0 for v in a)
                item.update(case="farkas_unbounded" if impossible else "zero_residual_feasible_for_row",
                    multiplier_exact="1" if impossible else "0",
                    raw_dual_lower_bound_exact=None if impossible else "0",
                    single_row_minimum_cost_exact=None if impossible else "0",
                    single_row_minimum_cost_is_infinite=impossible,
                    budget_four_infeasibility_proved=impossible, maximizing_hypothesis=None,
                    dual_feasibility_checked=True, primal_cost_identity_checked=not impossible)
            else:
                lam = 1/cap
                assert all(v*lam <= c for v, c in zip(a, costs))
                bound = rhs*lam
                minimum = max(Fraction(0), bound)
                best = next(j for j, ratio in enumerate(ratios) if ratio == cap)
                assert a[best] > 0
                if rhs > 0:
                    assert costs[best]*(rhs/a[best]) == minimum
                item.update(case="finite_cost", multiplier_exact=str(lam),
                    raw_dual_lower_bound_exact=str(bound), single_row_minimum_cost_exact=str(minimum),
                    single_row_minimum_cost_lower_float=lower_float(minimum),
                    single_row_minimum_cost_is_infinite=False,
                    budget_four_infeasibility_proved=bound > 4, maximizing_hypothesis=best,
                    dual_feasibility_checked=True, primal_cost_identity_checked=True)
                if minimum > max_bound or maximum_row is None:
                    max_bound, maximum_row = minimum, k
            current.append(item)
            all_rows.append(item)
            summary["row_formula_evaluations"] += 1
        witnesses = [v["constraint_index"] for v in current if v["budget_four_infeasibility_proved"]]
        summary["representations"][name] = dict(constraints=354, positive_rhs_rows=sum(v["positive_rhs"] for v in current),
            original_parent24_bytes_preserved=True, original_48_rms_exact=[str(f(float(v))) for v in scales],
            residual_cost_coefficients_exact=[str(v) for v in costs],
            zero_cap_rows=sum(v["efficiency_cap_exact"] == "0" for v in current),
            infinite_single_row_cost_rows=sum(v["single_row_minimum_cost_is_infinite"] for v in current),
            finite_maximum_single_row_cost_exact=str(max_bound),
            finite_maximum_single_row_cost_lower_float=lower_float(max_bound),
            finite_maximum_constraint_index=maximum_row,
            budget_four_witness_constraint_indices=witnesses,
            budget_four_infeasibility_proved=bool(witnesses),
            no_witness_is_not_feasibility_proof=not witnesses)
    assert summary["row_formula_evaluations"] == 708
    raw = b"".join((json.dumps(row, separators=(",", ":"), allow_nan=False)+"\n").encode() for row in all_rows)
    packed = gzip.compress(raw, compresslevel=9, mtime=0)
    (output/"ROW_BOUNDS.jsonl.gz").write_bytes(packed)
    summary.update(status="completed", elapsed_seconds=time.perf_counter()-started,
        row_archive_bytes=len(packed), row_archive_sha256=hashlib.sha256(packed).hexdigest(),
        decoded_rows_sha256=hashlib.sha256(raw).hexdigest(),
        scope="Exact saved weak-margin one-row costs only. No joint feasibility, ideal-q or unseen-data claim.")
    (output/"SUMMARY.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n")
    print(json.dumps(dict(status=summary["status"], execution_id=summary["execution_id"], lp_calls=0,
        budget_witnesses={name:v["budget_four_witness_constraint_indices"] for name, v in summary["representations"].items()},
        elapsed_seconds=summary["elapsed_seconds"]), separators=(",", ":")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("training-archive", "fit-archive", "output-directory", "source-commit"):
        parser.add_argument("--"+key, required=True)
    args = parser.parse_args()
    analyze(args.training_archive, args.fit_archive, args.output_directory, args.source_commit)
