"""Independent arithmetic audit of actual compact bytes and frozen FIELD.

This checker does not import the converter, HIA generator, or a financial model.
"""
from fractions import Fraction as F
import hashlib
import json
import math
import struct
import time

SOURCE_SHA = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
N, S, BOUND = 157, 2**58, 2**63
LENGTH = 26456
U = F(1, S)
MAGIC = int.from_bytes(bytes((72, 67, 70, 66, 81, 53, 56, 1)), "little")


def insist(ok, label):
    if not ok:
        raise ValueError(label)


def exact(value):
    insist(not isinstance(value, bool), "Boolean saved coefficient")
    insist(not isinstance(value, float) or math.isfinite(value), "Non-finite coefficient")
    return F(value)


def power_coefficients(left, right, q):
    # Coefficients are collected by powers from the three displayed terms.
    return [left] + [right-left+q[0]] + [
        q[k-1]-q[k-2] for k in range(2, 20)] + [-q[18]]


def nearest_relation(integer, value):
    distance = abs(integer-S*value)
    return distance < F(1, 2) or (distance == F(1, 2) and integer % 2 == 0)


def audit(field_raw, table_raw, construction, result, deadline, checkpoint=None):
    result.update(schema="hepta.hcsn.financial-feedback.independent-table-check.v1",
                  status="started", rows=[], checks={}, rounding_relations=0,
                  new_financial_calls=0, native_calls=0, new_ode_calls=0)
    insist(time.monotonic() < deadline, "Shared construction/checker deadline")
    field_sha = hashlib.sha256(field_raw).hexdigest()
    table_sha = hashlib.sha256(table_raw).hexdigest()
    result.update(field_sha256=field_sha, table_sha256=table_sha, table_bytes=len(table_raw))
    insist(field_sha == SOURCE_SHA and len(field_raw) == 6858811, "Frozen input")
    insist(len(table_raw) == LENGTH, "Actual table length")
    header = struct.unpack_from("<8Q", table_raw)
    insist(header == (MAGIC, 1, 58, N, 16*S, LENGTH, 0, 0), "Complete actual header")
    xs = struct.unpack_from("<158Q", table_raw, 64)
    ys = struct.unpack_from("<158q", table_raw, 1328)
    all_q = struct.unpack_from("<2983q", table_raw, 2592)
    original = json.loads(field_raw)
    insist(original["status"] == "accepted" and original["degree"] == 20
            and len(original["patches"]) == N, "Original shape")
    insist(xs[0] == 0 and xs[-1] == 16*S, "Global coordinates")
    field_error = coef_error = slope = qbound = addbound = bbound = F(0)
    previous_value = None
    for i, patch in enumerate(original["patches"]):
        insist(time.monotonic() < deadline, "Shared construction/checker deadline")
        left, right = exact(patch["left"]), exact(patch["right"])
        a, b = exact(patch["left_node"]["value"]), exact(patch["right_node"]["value"])
        q = list(map(exact, patch["q_coefficients"]))
        quantized = all_q[19*i:19*i+19]
        insist(patch["status"] == "accepted" and len(q) == 19, "Accepted full leaf")
        insist(F(xs[i], S) == left and F(xs[i+1], S) == right, "Exact actual coordinates")
        width = right-left
        insist(width in [F(1, 2**k) for k in range(2, 8)], "Declared dyadic width")
        if previous_value is not None:
            insist(a == previous_value, "Original adjacent endpoint equality")
        checks = ([nearest_relation(ys[i], a)] if i == 0 else [])
        checks.append(nearest_relation(ys[i+1], b))
        checks += [nearest_relation(v, w) for v, w in zip(quantized, q)]
        insist(all(checks), "Actual bytes do not implement nearest-even coefficients")
        result["rounding_relations"] += 19 + 1 + int(i == 0)
        aa, bb = F(ys[i], S), F(ys[i+1], S)
        qq = [F(v, S) for v in quantized]
        error = max(abs(aa-a), abs(bb-b)) + sum((abs(x-y) for x,y in zip(qq, q)), F(0))/4
        pn, po = power_coefficients(aa, bb, qq), power_coefficients(a, b, q)
        bernstein_values = [sum((pn[j]*F(math.comb(k, j), math.comb(20, j))
                                  for j in range(k+1)), F(0)) for k in range(21)]
        poly_bound = max(map(abs, bernstein_values))
        bound_q = sum(map(abs, quantized))
        bound_add = abs(ys[i]) + abs(ys[i+1]-ys[i]) + F(bound_q, 4)
        lipschitz = sum((abs(po[j])*j for j in range(1, 21)), F(0))/width
        delta = exact(patch["error_terms"]["total"])
        record = {"index": i, "nearest_even_actual_bytes": True,
                  "q_abs_bound": str(bound_q), "addition_abs_bound": str(bound_add),
                  "bernstein_abs_bound": str(poly_bound), "coefficient_error": str(error),
                  "lipschitz_bound": str(lipschitz), "status": "computed_before_gates"}
        result["rows"].append(record)
        if checkpoint is not None:
            checkpoint(result)
        insist(all(abs(v) < BOUND for v in [ys[i], ys[i+1], ys[i+1]-ys[i], *quantized]),
               "Signed scalars")
        insist(bound_q < BOUND and bound_add < BOUND, "Wide arithmetic")
        insist(poly_bound+F(15, 2)*U < 2, "Actual output encoding range")
        insist(error <= F(23, 8)*U and 0 <= delta <= F(1, 10**12), "Actual error components")
        field_error, coef_error = max(field_error, delta), max(coef_error, error)
        slope, qbound = max(slope, lipschitz), max(qbound, bound_q)
        addbound, bbound = max(addbound, bound_add), max(bbound, poly_bound)
        previous_value = b
        record["status"] = "passed"
    insist(field_error == exact(original["maximum_error"]), "Original maximum")
    extra = slope*U + coef_error + F(15, 2)*U + F(1, 2**53)
    derived = {"input_quantization": slope*U, "coefficient_quantization": coef_error,
               "horner_and_endpoint_operations": F(15, 2)*U,
               "binary64_encoding": F(1, 2**53), "additional_error": extra,
               "original_field_error": field_error, "ideal_field_total_error": field_error+extra,
               "original_polynomial_lipschitz": slope, "maximum_q_integer_abs": qbound,
               "maximum_addition_integer_abs": addbound,
               "maximum_quantized_real_polynomial_abs": bbound}
    insist(extra <= F(1, 10**14), "Original fixed extra-error gate")
    insist(construction["status"] == "accepted" and construction["field_sha256"] == field_sha
            and construction["table_sha256"] == table_sha
            and construction["table_bytes"] == LENGTH, "Producer identity")
    insist(all(exact(construction["uniform_bounds"][key]) == value
               for key, value in derived.items()), "Producer exact bounds differ")
    insist(result["rounding_relations"] == 3141, "Independent rounding count")
    insist(time.monotonic() < deadline, "Shared construction/checker final deadline")
    result.update(status="passed", accepted=True, unique_endpoints=158, patches=157,
                  uniform_bounds={key: str(value) for key,value in derived.items()},
                  checks={"actual_bytes_nearest_even": True,
                          "complete_shared_endpoint_geometry": True,
                          "signed_intermediate_and_bernstein_bounds": True,
                          "original_coefficient_and_input_error": True,
                          "complete_producer_bound_equality": True})
    if checkpoint is not None:
        checkpoint(result)
    return result
