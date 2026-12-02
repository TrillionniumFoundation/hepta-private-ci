"""Exact proof multipliers with rational residual cancellation by declared box rows."""
from fractions import Fraction as F
import math
import struct


def upward(value):
    value = F(value)
    rounded = float(value)
    if F(rounded) < value:
        rounded = math.nextafter(rounded,math.inf)
    assert F(math.nextafter(rounded,-math.inf)) < value <= F(rounded)
    return rounded


def outer_rhs(lp, enclosure, count):
    error = F(struct.unpack("<d",bytes.fromhex(enclosure["affine_error_upward_word"]))[0])
    assert error >= F(enclosure["affine_error_exact"])
    bounds = []
    for row in enclosure["thresholds"]:
        exact = (-F(int(row["lower_grid_integer"]),2**192) if row["terminal"]
                 else F(int(row["upper_grid_integer"]),2**192)) + error
        bounds.append(upward(exact))
    result = []
    for i in range(count):
        ti = int(lp["threshold_index"][i])
        assert 0 <= ti < len(bounds)
        assert bool(lp["row_kind"][i]) == enclosure["thresholds"][ti]["terminal"]
        assert lp["rhs"][i] <= bounds[ti]
        result.append(bounds[ti])
    return result


def construct(lp, returned_action_weights, outer, check=lambda:None):
    assert len(returned_action_weights) == len(outer)
    vector = [F(0) for _ in range(49)]
    inner_sum = outer_sum = F(0)
    support,negatives = [],[]
    for row,raw in enumerate(returned_action_weights):
        value = float(raw)
        assert math.isfinite(value)
        if row % 1024 == 0:
            check()
        if value < 0:
            negatives.append({"row":row,"original_f64_le_hex":struct.pack("<d",value).hex()})
        if value <= 0:
            continue
        multiplier = F(value)
        support.append({"row":row,"multiplier_exact":str(multiplier),"returned_f64_le_hex":struct.pack("<d",value).hex()})
        lo,hi = int(lp["pointers"][row]),int(lp["pointers"][row+1])
        for p in range(lo,hi):
            column = int(lp["columns"][p])
            assert 0 <= column < 49
            vector[column] += multiplier*F(float(lp["coefficients"][p]))
        inner_sum += multiplier*F(float(lp["rhs"][row]))
        outer_sum += multiplier*F(float(outer[row]))
    boxes = []
    for column,value in enumerate(vector):
        if value:
            boxes.append({"column":column,"direction":-1 if value > 0 else 1,
                "multiplier_exact":str(abs(value)),"rhs_exact":"8"})
    correction = 8*sum(map(abs,vector),F(0))
    return {"schema":"hepta.b49.exact-box-completed-multipliers.v1",
        "action_support":support,"projected_negative_action_entries":negatives,
        "negative_projection_scope":"Proof construction only; full original returned vector retained; no model endpoint exists.",
        "action_residual_exact":[str(v) for v in vector],"box_multipliers":boxes,
        "inner_action_sum_exact":str(inner_sum),"outer_action_sum_exact":str(outer_sum),
        "box_correction_exact":str(correction),"inner_total_rhs_exact":str(inner_sum+correction),
        "outer_total_rhs_exact":str(outer_sum+correction),
        "inner_contradiction":inner_sum+correction < 0,"outer_contradiction":outer_sum+correction < 0,
        "native_libm_claimed":False}


def verify(lp, outer, certificate, check=lambda:None):
    """Rebuild the total 49-column linear combination from serialized multipliers."""
    coefficients = [F(0)]*49
    totals = [F(0),F(0)]
    previous = -1
    for item in certificate["action_support"]:
        row = item["row"]
        assert type(row) is int and previous < row < len(outer)
        previous = row
        multiplier = F(item["multiplier_exact"])
        assert multiplier > 0
        assert F(struct.unpack("<d",bytes.fromhex(item["returned_f64_le_hex"]))[0]) == multiplier
        for p in range(int(lp["pointers"][row]),int(lp["pointers"][row+1])):
            column = int(lp["columns"][p])
            coefficients[column] += multiplier*F(float(lp["coefficients"][p]))
        totals[0] += multiplier*F(float(lp["rhs"][row]))
        totals[1] += multiplier*F(float(outer[row]))
        check()
    assert coefficients == [F(v) for v in certificate["action_residual_exact"]]
    assert totals == [F(certificate[k]) for k in ("inner_action_sum_exact","outer_action_sum_exact")]
    seen = set()
    box_sum = F(0)
    for item in certificate["box_multipliers"]:
        column,direction = item["column"],item["direction"]
        multiplier = F(item["multiplier_exact"])
        assert type(column) is int and 0 <= column < 49 and column not in seen
        seen.add(column)
        assert direction in (-1,1) and multiplier >= 0 and F(item["rhs_exact"]) == 8
        coefficients[column] += direction*multiplier
        box_sum += 8*multiplier
    assert all(value == 0 for value in coefficients)
    assert box_sum == F(certificate["box_correction_exact"])
    totals = [v+box_sum for v in totals]
    assert totals == [F(certificate[k]) for k in ("inner_total_rhs_exact","outer_total_rhs_exact")]
    assert certificate["inner_contradiction"] == (totals[0] < 0)
    assert certificate["outer_contradiction"] == (totals[1] < 0)
    return {"exact_nonnegative_multipliers":True,"exact_zero_stationarity_columns":49,
        "unused_epigraph_zero_columns":49,"action_support_rows":len(certificate["action_support"]),
        "box_support_rows":len(certificate["box_multipliers"]),
        "projected_negative_action_entries":len(certificate["projected_negative_action_entries"]),
        "inner_rhs_exact":str(totals[0]),"outer_rhs_exact":str(totals[1]),
        "inner_rhs_upward_f64":upward(totals[0]),"outer_rhs_upward_f64":upward(totals[1]),
        "inner_exact_farkas":totals[0] < 0,"relaxed_mathematical_outer_exact_farkas":totals[1] < 0,
        "native_program_impossibility_certified":False}
