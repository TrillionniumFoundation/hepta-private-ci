"""Fixed8 synthetic semantic groups. SOURCE ONLY until the root's one launch.

33 named requests:25 successful full returns and8 expected domain/branch
rejections. All requests/returns and complete case observations precede checks.
No NumPy, live MM4, target media, native, exp/log, model or codec invocation.
"""
from fractions import Fraction as F
import lower_math as lower


def row(label, target=F(0), other=0, score=F(1), extra=None):
    result = [F(-1000)]*94
    result[label] = target
    result[other] = score
    if extra is not None:
        result[extra[0]] = extra[1]
    return tuple(result)


def independent_hard_reference(observed, positions, logits, targets, numeric_values, numeric_targets):
    output = bytearray(observed)
    for p, l in zip(positions, logits, strict=True):
        output[p] = 33 + max(range(94), key=lambda i: l[i])
    a, b = bytes(output), targets
    previous = list(range(len(b)+1))
    all_rows = [tuple(previous)]
    for i, av in enumerate(a, 1):
        current = [i]
        for j, bv in enumerate(b, 1):
            current.append(min(previous[j]+1, current[j-1]+1, previous[j-1]+(av != bv)))
        previous = current; all_rows.append(tuple(current))
    qualities = [F(1)-F(previous[-1], max(1, len(a), len(b)))]
    codes, errors = [], []
    reference = ((3072, F(255, 2), F(255, 2), 255),
        (16000, F(32767), F(0), 65535), (12288, F(255, 2), F(255, 2), 255))
    for m in (1, 2, 3):
        n, scale, offset, denominator = reference[m-1]
        # Exact rational nearest-even reference, not the real media serializer.
        code = tuple(round(scale*x+offset) for x in numeric_values[m-1])
        error = sum(((c-t)**2 for c, t in zip(code, numeric_targets[m-1], strict=True)), 0)
        codes.append(code); errors.append(error)
        qualities.append(F(1)-F(error, n*denominator*denominator))
    q = tuple(qualities)
    return {"output_text": a, "edit_distance": previous[-1], "DP_rows": tuple(all_rows),
        "integer_codes": tuple(codes), "integer_squared_errors": tuple(errors),
        "qualities": q, "joint": sum(q, F(0))/8+min(q)/2,
        "reference": "rational nearest-even and byte Levenshtein; no codec invoked"}


def run(journal):
    reports = []
    call = journal.call

    def finish(name, inputs, observations, checks):
        report = {"case": name, "inputs": inputs, "observations": observations,
            "checks": tuple({"name": key, "passed": bool(value)} for key, value in checks)}
        journal.save(name + ".complete_return.json", report)
        reports.append(report)
        if not all(item["passed"] for item in report["checks"]):
            raise AssertionError(name + ": fixed check failed; no change of scale or branch")

    labels = (65, 67)
    logits = (row(labels[0]), row(labels[1], target=F(2)))
    direction = tuple(tuple(F(1) if k == label else -F(1) if k == 0 else F(0)
        for k in range(94)) for label in labels)
    h = F(1, 1024)
    inputs = {"logits": logits, "labels": labels, "length": 4, "direction": direction, "h": h}
    journal.save("Q01.input.json", inputs)
    center = call("Q01.text", lower.text_lower, logits, labels, byte_length=4)
    plus = call("Q01.plus", lower.text_lower,
        tuple(tuple(x+h*d for x, d in zip(l, ds, strict=True)) for l, ds in zip(logits, direction, strict=True)), labels, byte_length=4)
    minus = call("Q01.minus", lower.text_lower,
        tuple(tuple(x-h*d for x, d in zip(l, ds, strict=True)) for l, ds in zip(logits, direction, strict=True)), labels, byte_length=4)
    dot = sum((g*d for gs, ds in zip(center["gradient"], direction, strict=True) for g, d in zip(gs, ds, strict=True)), F(0))
    fd = (plus["value"]-minus["value"])/(2*h)
    finish("Q01", inputs, {"center": center, "plus": plus, "minus": minus, "dot": dot, "FD": fd},
        (("exact_branch_FD", dot == fd == F(1, 256)), ("ordinary", center["ordinary_derivative"]),
         ("text_mistake_lower", center["value"] == F(1, 2) <= F(3, 4))))

    inputs = {"before": (row(1, score=F(2)),), "after": (row(1, score=F(1)),), "label": (1,), "length": 2}
    journal.save("Q02.input.json", inputs)
    before = call("Q02.before", lower.text_lower, inputs["before"], (1,), byte_length=2)
    after = call("Q02.after", lower.text_lower, inputs["after"], (1,), byte_length=2)
    winner_before = max(range(94), key=lambda i: inputs["before"][0][i])
    winner_after = max(range(94), key=lambda i: inputs["after"][0][i])
    finish("Q02", inputs, {"before": before, "after": after, "winners": (winner_before, winner_after), "hard_quality": F(1, 2)},
        (("lower_improves", after["value"] > before["value"]),
         ("hard_output_unchanged", winner_before == winner_after == 0),
         ("no_adoption_implication", after["value"] <= F(1, 2))))

    inputs = {"hard_tie": (row(1, score=F(0)),),
        "competitor_tie": (row(2, score=F(0), extra=(1, F(0))),),
        "hinge_zero": (row(1, target=F(256), score=F(0)),)}
    journal.save("Q03.input.json", inputs)
    hard_tie = call("Q03.hard_argmax_tie", lower.text_lower, inputs["hard_tie"], (1,), byte_length=2)
    tied = call("Q03.competing_max_tie", lower.text_lower, inputs["competitor_tie"], (2,), byte_length=2)
    reject_tie = call("Q03.reject_selected_tie_VJP", lower.require_ordinary, tied, expect=ValueError)
    hinge = call("Q03.hinge_zero", lower.text_lower, inputs["hinge_zero"], (1,), byte_length=2)
    reject_hinge = call("Q03.reject_hinge_VJP", lower.require_ordinary, hinge, expect=ValueError)
    finish("Q03", inputs, {"hard_tie": hard_tie, "competitor_tie": tied, "hinge": hinge,
        "rejections": (reject_tie, reject_hinge)},
        (("hard_tie_still_valid_bound", hard_tie["value"] == F(1, 2)),
         ("surrogate_can_be_ordinary_at_hard_tie", hard_tie["ordinary_derivative"]),
         ("surrogate_ties_not_ordinary", not tied["ordinary_derivative"] and not hinge["ordinary_derivative"])))

    numeric_inputs = ((1, (F(0),), (128,)), (2, (F(-1),), (-32768,)), (3, (F(0),), (127,)))
    journal.save("Q04.input.json", {"rows": numeric_inputs})
    records = tuple(call("Q04.numeric%d" % m, lower.numeric_lower, m, x, t) for m, x, t in numeric_inputs)
    hard_errors = (0, 1, 1)
    finish("Q04", {"rows": numeric_inputs}, {"returns": records, "hard_squared_errors": hard_errors},
        tuple(("integer_upper_%d" % i, F(e) <= r["integer_squared_error_upper"]) for i, (e, r) in enumerate(zip(hard_errors, records, strict=True)))
        + (("PCM_full_target_minus32768_retained", numeric_inputs[1][2] == (-32768,)),))

    inputs = {"mode": 1, "output": (F(0),), "target": (118,), "h": h}
    journal.save("Q05.input.json", inputs)
    c = call("Q05.numeric", lower.numeric_lower, 1, (F(0),), (118,))
    p = call("Q05.plus", lower.numeric_lower, 1, (h,), (118,))
    m = call("Q05.minus", lower.numeric_lower, 1, (-h,), (118,))
    fd = (p["value"]-m["value"])/(2*h)
    finish("Q05", inputs, {"center": c, "plus": p, "minus": m, "FD": fd},
        (("quadratic_centered_FD_exact", fd == c["gradient"][0]),
         ("three_ordinary_points", c["ordinary_derivative"] and p["ordinary_derivative"] and m["ordinary_derivative"])))

    inputs = {"unique": (F(1, 4), F(1, 2), F(3, 4), F(1)), "tie": (F(1, 4), F(1, 4), F(1, 2), F(3, 4))}
    journal.save("Q06.input.json", inputs)
    unique = call("Q06.unique_min", lower.joint_lower, inputs["unique"])
    tied = call("Q06.tied_min", lower.joint_lower, inputs["tie"])
    reject_joint = call("Q06.reject_min_VJP", lower.require_ordinary, tied, expect=ValueError)
    clipped = call("Q06.negative_raw_clip", lower.text_lower, (row(1, score=F(256)),), (1,), byte_length=1)
    floor = call("Q06.floor_boundary", lower.text_lower, (row(1, score=F(0)),), (1,), byte_length=1)
    reject_floor = call("Q06.reject_floor_VJP", lower.require_ordinary, floor, expect=ValueError)
    finish("Q06", inputs, {"joint": unique, "tie": tied, "clipped": clipped, "floor": floor,
        "rejections": (reject_joint, reject_floor)},
        (("exact_original_joint_formula", unique["value"] == F(7, 16)),
         ("positive_weights_sum1", sum(unique["gradient"], F(0)) == 1 and min(unique["gradient"]) > 0),
         ("legal_strict_clip", clipped["value"] == 0 and clipped["ordinary_derivative"] and all(x == 0 for x in clipped["gradient"][0])),
         ("floor_boundary_rejected", not floor["ordinary_derivative"])))

    inputs = {"observed": b"a_c_", "positions": (1, 3), "target": b"abcd"}
    journal.save("Q07.input.json", inputs)
    geometry = call("Q07.geometry", lower.text_geometry, b"a_c_", (1, 3), b"abcd")
    r1 = call("Q07.reject_length", lower.text_geometry, b"a_c_", (1, 3), b"abcde", expect=ValueError)
    r2 = call("Q07.reject_visible", lower.text_geometry, b"a_c_", (1, 3), b"zbcd", expect=ValueError)
    r3 = call("Q07.reject_nonASCII", lower.text_geometry, b"__", (0, 1), bytes((195, 169)), expect=ValueError)
    r4 = call("Q07.reject_float", lower.numeric_lower, 1, (0.0,), (128,), expect=ValueError)
    finish("Q07", inputs, {"geometry": geometry, "rejections": (r1, r2, r3, r4)},
        (("all_missing_labels", geometry["labels"] == (98, 100)),
         ("four_real_domain_rejections", all(r["expected_rejection"] for r in (r1, r2, r3, r4)))))

    nums = tuple(x for _, x, _ in numeric_inputs)
    targets = tuple(t for _, _, t in numeric_inputs)
    inputs = {"observed": b"a_c_", "positions": (1, 3), "text_logits": logits,
        "target_text": b"abcd", "numeric_values": nums, "numeric_targets": targets}
    journal.save("Q08.input.json", inputs)
    tx = call("Q08.text", lower.text_lower, logits, labels, byte_length=4)
    num = tuple(call("Q08.numeric%d" % mode, lower.numeric_lower, mode, nums[mode-1], targets[mode-1]) for mode in (1, 2, 3))
    joint = call("Q08.joint", lower.joint_lower, (tx["value"],) + tuple(n["value"] for n in num))
    hard = call("Q08.independent_hard_reference", independent_hard_reference,
        b"a_c_", (1, 3), logits, b"abcd", nums, targets)
    finish("Q08", inputs, {"text": tx, "numeric": num, "joint": joint, "hard": hard},
        (("modal_lower_bounds", all(a <= b for a, b in zip(joint["qualities"], hard["qualities"], strict=True))),
         ("original_joint_lower_bound", 0 <= joint["value"] <= hard["joint"] <= 1),
         ("actual_reference_text", hard["output_text"] == b"a!cd"),
         ("actual_reference_edit_distance", hard["edit_distance"] == 1)))
    counts_ok = journal.counts == {"requests": 33, "returns": 25, "expected_rejections": 8}
    result = {"schema": "ndu.mm4.hard-lower.fixed-eight-qualification.v1", "passed": counts_ok,
        "groups": tuple(reports), "counts": dict(journal.counts), "expected_requests": 33,
        "expected_returns": 25, "expected_rejections": 8,
        "synthetic_only": True, "live_vector_qualification": False,
        "new_model_codec_native_target_encoder_calls": 0, "optimizer_steps": 0}
    journal.save("RESULT.json", result)
    if not counts_ok:
        raise AssertionError("Fixed request/return/rejection matrix differs")
    return result
