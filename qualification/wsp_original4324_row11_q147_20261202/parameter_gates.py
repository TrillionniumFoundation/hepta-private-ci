"""Fixed row11/B repair, free Q147 box, source-only radius and exact inverse."""
from fractions import Fraction as F
import copy
import json
import math
import numpy as np
import inputs as inp
import plan_math as pm

ROW = 11
INDICES = np.asarray([i for a in range(3) for i in list(range(4128 + 48*a, 4176 + 48*a)) + [4320 + a]], dtype="<i8")
BODY = list(range(4128))
BELIEF = list(range(4272, 4320)) + [4323]
FIXED_CHANGED = set(range(85*ROW, 85*(ROW+1))) | {4080 + ROW} | set(BELIEF)


def fixed_checkpoint(original):
    result = copy.deepcopy(original)
    net = result["network"]
    net["w1"][ROW] = [0.0] * 85
    net["w1"][ROW][83] = 2.0
    net["b1"][ROW] = -1.0
    net["w2"][3] = [0.0] * 48
    net["w2"][3][ROW] = 2.0
    net["b2"][3] = 0.0
    return result


def upward_sqrt(square):
    assert square >= 0
    value = math.sqrt(float(square))
    while F(value)**2 < square:
        value = math.nextafter(value, math.inf)
    while value > 0 and F(math.nextafter(value, -math.inf))**2 >= square:
        value = math.nextafter(value, -math.inf)
    assert F(value)**2 >= square
    assert value == 0 or F(math.nextafter(value, -math.inf))**2 < square
    return value


def radius(original):
    before = inp.network_words(original)
    fixed = inp.network_words(fixed_checkpoint(original))
    assert np.all(np.abs(before[INDICES]) <= 8), "original Q must be admitted by the fixed box"
    fixed_square = sum(((F(float(fixed[i])) - F(float(before[i])))**2 for i in FIXED_CHANGED), F(0))
    q_square = sum(((8 + abs(F(float(before[i]))))**2 for i in INDICES), F(0))
    square = fixed_square + q_square
    bound = upward_sqrt(square)
    assert math.isfinite(bound) and bound > 0
    return bound, square, fixed_square, q_square


def verify(original, candidate):
    before, after = inp.network_words(original), inp.network_words(candidate)
    fixed = inp.network_words(fixed_checkpoint(original))
    assert np.isfinite(after).all() and np.all(np.abs(after[INDICES]) <= 8)
    assert {k:v for k,v in original.items() if k != "network"} == {k:v for k,v in candidate.items() if k != "network"}
    free = set(map(int, INDICES))
    for i in range(4324):
        if i not in free:
            assert before[i].tobytes() == fixed[i].tobytes() or i in FIXED_CHANGED
            assert after[i].tobytes() == fixed[i].tobytes()
    changed = np.flatnonzero(before.view("<u8") != after.view("<u8"))
    assert len(changed) <= 282 and set(map(int, changed)) <= FIXED_CHANGED | free
    delta = [F(float(a)) - F(float(b)) for a,b in zip(after, before)]
    actual = sum((value*value for value in delta), F(0))
    bound, source_square, fixed_square, q_square = radius(original)
    assert actual <= source_square <= F(bound)**2
    layers = {}
    for name, indices in (("body", BODY), ("Q", list(INDICES)), ("belief", BELIEF)):
        changed_square = sum((delta[i]**2 for i in indices), F(0))
        old_square = sum((F(float(before[i]))**2 for i in indices), F(0))
        layers[name] = {"displacement_squared_exact": str(changed_square), "original_squared_exact": str(old_square),
            "absolute_l2_upward_f64": upward_sqrt(changed_square),
            "relative_l2_approx": math.sqrt(float(changed_square/old_square)) if old_square else None}
    report = {"changed_words": len(changed), "maximum_changed_words": 282,
        "fixed_row11_B_and_free_Q_support_exact": True, "other_47_body_rows_and_biases_identical": True,
        "joint_squared_exact": str(actual), "joint_l2_upward_f64": upward_sqrt(actual),
        "l1_displacement_exact": str(sum(map(abs, delta), F(0))),
        "linfinity_displacement_exact": str(max(map(abs, delta))), "layers": layers,
        "radius_source_square_exact": str(source_square), "radius_fixed_body_B_square_exact": str(fixed_square),
        "radius_Q_box_square_exact": str(q_square), "radius_word": pm.words([bound]), "radius": bound,
        "source_only_minimal_outward_radius": True, "joint_norm_pass": True,
        "coefficient_box_and_declared_joint_norm_passed": True,
        "old_common_beta_and_Q_score_displacement_cap_not_claimed": True}
    return before, after, changed, report


def materialize(data, proposed, out):
    assert proposed.shape == (147,) and np.isfinite(proposed).all()
    candidate = fixed_checkpoint(data["checkpoint"])
    for a in range(3):
        candidate["network"]["w2"][a] = [float(v) for v in proposed[49*a:49*a+48]]
        candidate["network"]["b2"][a] = float(proposed[49*a+48])
    before, after, changed, report = verify(data["checkpoint"], candidate)
    assert after[INDICES].tobytes() == proposed.astype("<f8", copy=False).tobytes()
    raw = (json.dumps(candidate, separators=(",", ":"), allow_nan=False) + "\n").encode()
    assert inp.network_words(inp.loads(raw)).tobytes() == after.tobytes()
    inverse = after.copy()
    patch = []
    for i in changed:
        patch.append({"index": int(i), "original_word_le_hex": before[i].tobytes().hex(),
                      "candidate_word_le_hex": after[i].tobytes().hex()})
        inverse[i] = before[i]
    assert inverse.tobytes() == before.tobytes()
    inp.write_bytes(out / "CANDIDATE_CHECKPOINT.private.json", raw)
    inp.write_json(out / "PATCH_AND_EXACT_NORM.private.json", {"proof": report, "patch": patch, "exact_inverse_words": True})
    with (out / "PARAMETER_WORDS.private.npz").open("xb") as handle:
        np.savez_compressed(handle, original=before, candidate=after, inverse=inverse)
        handle.flush()
        import os
        os.fsync(handle.fileno())
    return report, {"path": str(out / "CANDIDATE_CHECKPOINT.private.json"), "bytes": len(raw), "sha256": inp.sha(raw)}
