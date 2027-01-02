"""Original saved TRAIN adapter and three decision-cell LPs.
No heldout/exposed input is accepted. No score, filter, encoder or candidate writes.
"""
from fractions import Fraction as Q
import struct
from .original import bounded_io as B
from .original import input_adapter as I
from .original import primary12_algebra as D
from .original import independent_input_check as V

KINDS = ("IDEAL", "SUFFICIENT_FP64_CONDITIONAL", "NECESSARY_FP64_CONDITIONAL")

def need(ok, code):
    if not ok:
        raise ValueError(code)

def bounded(x):
    return D.bounded(x, True)

def total(items):
    out = Q()
    for x in items:
        out = bounded(out+x)
    return out

def inner(x, y):
    need(len(x) == len(y), "DECISION_DOT_DIMENSION")
    return total(bounded(a*b) for a, b in zip(x, y))

def prepare(archive_raw, deadline, emit, save):
    need(not B.COUNTS and B.WORK_DEADLINE is None, "FRESH_ORIGINAL_ADAPTER_STATE")
    B.WORK_DEADLINE = deadline
    counts = {}
    def mark(k, n=1):
        counts[k] = counts.get(k, 0)+n
    emit("DECISION_SETUP_INTENT", {"TRAIN": 384, "protected": 354,
         "unprotected": 30, "exposed_input_count": 0})
    mark("archive_adapter_entered")
    saved = I.archive_inputs(archive_raw)
    mark("archive_adapter_returned")
    mark("representation_adapter_entered")
    data = I.representation_inputs(saved, "hcsn")
    mark("representation_adapter_returned")
    mark("original_domain_builder_entered")
    domain = D.derive_primary12(data["current_raw"], data["parent_raw"],
                               data["rms"], data["protected_rows"])
    mark("original_domain_builder_returned")
    mark("independent_domain_check_entered")
    domain_check = V.verify_construction(domain, data["current_raw"], data["parent_raw"],
                                        data["rms"], data["protected_rows"])
    mark("independent_domain_check_returned")
    need(len(domain["rows"]) == 379, "ALL_ORIGINAL_ROWS")
    save("DOMAIN.private.json", domain)
    save("DOMAIN_CHECK.private.json", domain_check)
    current, _ = D.T.rows_from_bytes(data["current_raw"])
    mark("decision_old_field_F32_words_decoded", 96)
    protected = {r["original_index"]: r for r in data["protected_rows"]}
    need(len(protected) == 354, "ORIGINAL_PROTECTION_PARTITION")
    unprotected = tuple(i for i in range(384) if i not in protected)
    need(len(unprotected) == 30, "EXACT_THIRTY_UNPROTECTED")
    labels = []
    for row in saved["train"]:
        y = row["label"]
        need(type(y) is int and y in (-1, 1), "EXISTING_TRAIN_LABEL")
        labels.append(y)
    mark("existing_TRAIN_labels_used", 384)
    protected_correct = sum(protected[i]["sign"] == labels[i] for i in protected)
    need(protected_correct == 332, "FROZEN_PROTECTED_SIGN_TRUTH_IDENTITY")
    rows = []
    for i in unprotected:
        B.check_time()
        row = saved["train"][i]
        old = row["features"]["hcsn"]
        need(type(old) is list and len(old) == 24 and
             all(type(v) in (int, float) for v in old), "UNPROTECTED_OLD24_SCHEMA")
        _, oldq = B.finite_words(struct.pack("<24d", *map(float, old)), 64,
                                 "unprotected_old24_F64_values_decoded")
        need(all(abs(x) <= B.FEATURE_LIMIT for x in oldq), "ORIGINAL_FEATURE_RANGE")
        features = oldq+saved["q"][i]
        b = inner(oldq, tuple(current[1][j]-current[0][j] for j in range(24)))
        absolute = total(abs(features[j])*(abs(current[0][j])+abs(current[1][j]))
                         for j in range(24))
        d = tuple(features[24+2*k]-features[25+2*k] for k in range(12))
        mass = tuple(features[24+2*k]+features[25+2*k] for k in range(12))
        e0 = bounded(D.T.GAMMA_99*absolute+D.T.UNDERFLOW)
        error = tuple(bounded(D.T.GAMMA_99*v) for v in mass)
        need(e0 >= 0 and all(v >= 0 for v in error), "OUTWARD_NONNEGATIVE_ERROR")
        rows.append({"original_index": i, "row_id": row["row_id"], "label": labels[i],
                     "features": features, "bias": b, "linear": d,
                     "absolute_old": absolute, "error_constant": e0, "error_linear": error})
        mark("unprotected_affine_rows_built")
    rows = tuple(rows)
    verify_truth_rows(rows, data["current_raw"], counts)
    save("UNPROTECTED_TRUTH_ROWS.private.json", rows)
    scope = {"schema": "hepta.train30.input-scope.v1", "representation": "hcsn",
             "TRAIN_rows": 384, "protected": 354, "unprotected": 30,
             "protected_correct_if_actual_sign_contract_holds": protected_correct,
             "protected_wrong_signs": 354-protected_correct,
             "fixed_sample_correct_upper_bound": protected_correct+30,
             "bound_attainability_proved": False, "full_trajectory_NDU_bound": False,
             "unprotected_original_indices": unprotected,
             "unprotected_original_row_ids": tuple(r["row_id"] for r in rows),
             "mirror_constraints_collapsed": False,
             "old48_physical_words": domain["original_old24_words"],
             "actual_backend_qualified": False, "new_labels": 0, "exposed_rows": 0,
             "decoder_counts": dict(B.COUNTS), "construction_counts": dict(counts)}
    save("INPUT_SCOPE.private.json", scope)
    return domain, rows, scope

def build_lp(domain, truth, kind):
    need(kind in KINDS and len(truth) == 30, "FIXED_MODEL_AND_TRUTH_ROWS")
    rows = [dict(r, coefficients=r["coefficients"]+(Q(),)) for r in domain["rows"]]
    adjustment = 0 if kind == "IDEAL" else -1 if kind == "SUFFICIENT_FP64_CONDITIONAL" else 1
    margins = []
    for r in truth:
        b = bounded(r["label"]*r["bias"]+adjustment*r["error_constant"])
        v = tuple(bounded(r["label"]*x+adjustment*e) for x, e in
                  zip(r["linear"], r["error_linear"]))
        rows.append({"name": "truth_"+str(r["row_id"]), "constant": b,
                     "coefficients": v+(Q(-1),),
                     "origin": {"kind": "UNPROTECTED_TRAIN_TRUTH", "model": kind,
                                "row_id": r["row_id"], "original_index": r["original_index"],
                                "label": r["label"]}})
        margins.append(bounded(b+inner(v, domain["a0"])))
    need(len(rows) == 409, "ALL_379_PLUS_30")
    anchor = domain["a0"]+(min(margins)-1,)
    return tuple(rows), anchor

def verify_truth_rows(rows, current_raw, counts):
    """Independent physical four-word expansion, separate from merged d/m construction."""
    _, w = V.field(current_raw)
    counts["independent_truth_F32_words_decoded"] = 96
    gamma, tiny = Q(99, (1 << 53)-99), Q(196, 1 << 1074)
    unit = (Q(-1, 2), Q(1, 2), Q(1, 2), Q(-1, 2))
    need(len(rows) == 30, "INDEPENDENT_THIRTY_TRUTHS")
    for row in rows:
        B.check_time()
        h = row["features"]
        need(type(h) is tuple and len(h) == 48, "INDEPENDENT_FEATURE_DIMENSION")
        first = V.total(V.times(h[j], w[j]) for j in range(24))
        second = V.total(V.times(h[j], w[48+j]) for j in range(24))
        absolute = V.total(abs(V.times(h[j], w[48*r+j]))
                           for r in range(2) for j in range(24))
        need(row["bias"] == second-first and row["absolute_old"] == absolute,
             "INDEPENDENT_OLD_TWO_ROW_IDENTITY")
        linear, errors = [], []
        for k in range(12):
            pair = (h[24+2*k], h[25+2*k])
            low = V.total(V.times(x, y) for x, y in zip(pair, unit[:2]))
            high = V.total(V.times(x, y) for x, y in zip(pair, unit[2:]))
            magnitude = V.total(abs(V.times(x, y)) for x, y in zip(pair+pair, unit))
            linear.append(high-low)
            errors.append(V.times(gamma, magnitude))
        need(tuple(linear) == row["linear"] and tuple(errors) == row["error_linear"]
             and gamma*absolute+tiny == row["error_constant"], "INDEPENDENT_TRUTH_BOUNDS")
    counts["independent_truth_rows_checked"] = 30
    counts["independent_truth_coordinate_checks"] = 360
