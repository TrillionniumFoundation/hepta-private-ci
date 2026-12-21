"""Fixed exact-rational examples for online cell composition; no model or observational-data IO."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_value(value):
    if isinstance(value, F):
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {k: json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(v) for v in value]
    return value


def dot(left, right):
    return sum((a*b for a, b in zip(left, right)), F(0))


def norm2(value):
    return dot(value, value)


def gate1(x, center, radius2):
    distance2 = (x-center)**2
    return F(0) if distance2 >= radius2 else (1-distance2/radius2)**2


def margin_separated(distance2, old_radius2, new_radius2, gamma=F(0)):
    assert distance2 >= 0 and old_radius2 > 0 and new_radius2 > 0 and 0 <= gamma < 1
    old = old_radius2/(1-gamma)
    new = new_radius2/(1-gamma)
    x = distance2-old-4*new
    return x >= 0 and x*x >= 16*old*new


def safe_append():
    gamma = F(130, 2**53-130)
    exact = margin_separated(F(9), F(1), F(1, 4))
    expanded = margin_separated(F(9), F(1), F(1, 4), gamma)
    new_at_old_samples = [gate1(x, F(4), F(1, 4))*2*x for x in (F(0), F(1), F(2))]
    assert exact and expanded and new_at_old_samples == [0, 0, 0]
    return {"exact_margin_passed": exact, "expanded_margin_passed": expanded,
            "new_increment_at_old_interval_samples": new_at_old_samples}


def finite_anchor_vs_region():
    old_center, new_center, new_radius2 = F(1), F(3, 2), F(1, 16)
    anchor_increment = gate1(old_center, new_center, new_radius2)*old_center
    interior_increment = gate1(new_center, new_center, new_radius2)*new_center
    assert anchor_increment == 0 and interior_increment == F(3, 2)
    assert not margin_separated((new_center-old_center)**2, F(1), new_radius2)
    return {"old_anchor_increment": anchor_increment, "old_region_interior_increment": interior_increment}


def finite_span_projection():
    anchor, center = (F(1), F(0)), (F(1), F(1))
    projected, center_aligned = (F(0), F(1)), (F(1, 2), F(1, 2))
    assert dot(projected, anchor) == 0 and dot(projected, center) == 1
    assert dot(center_aligned, center) == 1 and dot(center_aligned, anchor) == F(1, 2)
    assert norm2(projected)/2 == F(1, 2)
    return {"projected_energy": norm2(projected)/2,
            "center_aligned_anchor_change": dot(center_aligned, anchor),
            "new_direction_changes_the_parameterization": True}


def conflicting_confidence():
    rho = F(19, 20)
    assert 2*rho > 1 and F(1, 4) < rho*rho
    return {"sum_required_probabilities": 2*rho,
            "two_distinct_label_product_upper": F(1, 4), "two_path_required_product": rho*rho}


def nearest_center_miss():
    centers, radii2, h = (F(1), F(11)), (F(1, 100), F(121, 4)), F(23, 4)
    distances = [(h-c)**2 for c in centers]
    nearest = min(range(2), key=lambda i: distances[i])
    active = [i for i in range(2) if distances[i] < radii2[i]]
    assert nearest == 0 and active == [1]
    assert F(10) > F(1, 10)+F(11, 2)
    return {"nearest_center": nearest, "active_cell": active[0], "squared_distances": distances}


def risk_composition():
    points = (F(1), F(4))
    old = [gate1(h, F(1), F(1))*h for h in points]
    new = [gate1(h, F(4), F(1, 4))*2*h for h in points]
    total = sum(((x+y)**2 for x, y in zip(old, new)), F(0))/(2*len(points))
    separate = (sum((x*x for x in old), F(0))+sum((x*x for x in new), F(0)))/(2*len(points))
    assert total == separate == F(65, 4)
    assert F(2)**2/2 == 2 and (F(1)**2+F(1)**2)/2 == 1
    return {"disjoint_half_mean_risk": total, "overlap_aligned_risk": F(2),
            "overlap_separate_risk_sum": F(1), "overlap_opposite_risk": F(0)}


def qs_not_geometry():
    old, collision, far = (F(1), F(0)), (F(1), F(0)), (F(-1), F(0))
    q1, q2 = norm2(collision), norm2(far)
    d1 = norm2(tuple(a-b for a, b in zip(old, collision)))
    d2 = norm2(tuple(a-b for a, b in zip(old, far)))
    assert q1 == q2 == 1 and d1 == 0 and d2 == 4
    assert not margin_separated(d1, F(1, 16), F(1, 16))
    assert margin_separated(d2, F(1, 16), F(1, 16))
    return {"shared_q": q1, "shared_s_zero_head_two_classes": F(0),
            "collision_distance2": d1, "separated_distance2": d2}


def exhausted_path_budget():
    alpha_total, old_loss = F(1, 20), F(1, 20)
    assert alpha_total-old_loss == 0
    return {"new_loss_budget": F(0),
            "finite_new_softmax_loss_strictly_positive_is_the_proved_analytic_premise": True}


CASES = (safe_append, finite_anchor_vs_region, finite_span_projection,
         conflicting_confidence, nearest_center_miss, risk_composition,
         qs_not_geometry, exhausted_path_budget)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("protocol", "manifest", "output"):
        ap.add_argument("--"+key, type=Path, required=True)
    a = ap.parse_args()
    if a.output.exists():
        raise FileExistsError("no overwrite")
    start, cpu = time.perf_counter(), time.process_time()
    paths = {"source": Path(__file__), "protocol": a.protocol}
    before = {k: digest(v) for k, v in paths.items()}
    assert before == json.loads(a.manifest.read_text())["sha256"]
    protocol = json.loads(a.protocol.read_text())
    assert protocol["case_ids"] == [fn.__name__ for fn in CASES]
    records = []
    for fn in CASES:
        try:
            value = fn()
            records.append({"case": fn.__name__, "passed": True, "details": value})
        except Exception as error:
            records.append({"case": fn.__name__, "passed": False,
                            "error": {"type": type(error).__name__, "message": str(error)}})
    unchanged = before == {k: digest(v) for k, v in paths.items()}
    result = {"schema": "pft.local-field.online-composition.examples.v1",
        "completed": True, "all_passed": unchanged and all(x["passed"] for x in records),
        "source_inputs_unchanged": unchanged, "input_source_sha256": before,
        "manifest_sha256": digest(a.manifest), "records": records,
        "arithmetic": "integers/Fraction only, except execution clocks",
        "scope": "predeclared synthetic boundary examples, not a replacement for universal proofs",
        "model_calls": 0, "third_panel_reads": 0, "actual_candidate_changes": 0,
        "synthetic_parameter_fits": 0,
        "wall_seconds": time.perf_counter()-start, "cpu_seconds": time.process_time()-cpu}
    with a.output.open("x") as out:
        json.dump(json_value(result), out, indent=2, allow_nan=False)
        out.write("\n")
    print(json.dumps({"completed": True, "all_passed": result["all_passed"],
                     "cases": len(records), "result_sha256": digest(a.output),
                     "wall_seconds": result["wall_seconds"], "cpu_seconds": result["cpu_seconds"]}))
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
