"""Compile the exact antisymmetric structure of frozen binary readout fields."""
from fractions import Fraction
import hashlib
import math
import struct

F = Fraction.from_float

def finite_values(values, length):
    result = tuple(float(v) for v in values)
    if len(result) != length or not all(math.isfinite(v) for v in result):
        raise ValueError("Wrong shape or non-finite real input")
    return result

def compile_head(rows):
    if len(rows) != 2:
        raise ValueError("Two centered rows required")
    negative, positive = (finite_values(row,48) for row in rows)
    if any(F(a)+F(b) != 0 for a,b in zip(negative,positive)):
        raise ValueError("The binary field is not centered")
    flattened = negative+positive
    raw = struct.pack("<96f",*flattened)
    if struct.unpack("<96f",raw) != flattened:
        raise ValueError("Exact finite F32 fields required")
    weights = tuple(b-a for a,b in zip(negative,positive))
    if any(F(weights[j]) != F(positive[j])-F(negative[j]) for j in range(48)):
        raise ValueError("Score coefficient subtraction was not exact")
    if any(weights[24+2*k] != -weights[25+2*k] for k in range(12)):
        raise ValueError("Posterior coefficient pairs are not antisymmetric")
    legacy = [(j,weights[j]) for j in range(24) if weights[j] != 0]
    belief = [(k,weights[24+2*k]) for k in range(12) if weights[24+2*k] != 0]
    coefficients = tuple(w for _,w in legacy+belief)
    for w in coefficients:
        if struct.unpack("<f",struct.pack("<f",w))[0] != w:
            raise ValueError("Reduced score coefficient is not exactly F32")
    return {
        "schema": "hepta.hcsn.frozen-sparse-head.v1",
        "field_f32le_sha256": hashlib.sha256(raw).hexdigest(),
        "legacy_terms": [{"index":j,"coefficient_hex":w.hex()} for j,w in legacy],
        "belief_terms": [{"hypothesis":k,"coefficient_hex":w.hex()} for k,w in belief],
        "joint_order": "hypothesis-major plus,minus; p=(.6,.75,.9), h=(0,.02,.1,.3)",
        "real_arithmetic_equivalent": True,
        "numeric_f32_coefficient_bytes": 4*len(coefficients),
        "original_two_class_f32_bytes": len(raw),
        "operation_counts_on_stored_features": {
            "multiplications":len(coefficients),
            "additions_and_subtractions":len(belief)+max(0,len(coefficients)-1)},
        "does_not_compress_filter_state": True,
    }

def terms(head, h, q):
    h,q = finite_values(h,24),finite_values(q,24)
    result = []
    for term in head["legacy_terms"]:
        coefficient = float.fromhex(term["coefficient_hex"])
        result.append(coefficient*h[term["index"]])
    for term in head["belief_terms"]:
        k = term["hypothesis"]
        coefficient = float.fromhex(term["coefficient_hex"])
        result.append(coefficient*(q[2*k]-q[2*k+1]))
    if not all(math.isfinite(x) for x in result):
        raise ValueError("Non-finite sparse arithmetic")
    return result

def evaluate(head, h, q):
    values = terms(head,h,q)
    if not values:
        return 0.
    result = values[0]
    for value in values[1:]:
        result = result+value
        if not math.isfinite(result):
            raise ValueError("Non-finite sparse sum")
    return result

def evaluate_with_saved_roundoff(head, h, q):
    """Exact local rounding bounds for this input; not a speed benchmark."""
    h,q = finite_values(h,24),finite_values(q,24)
    values,errors = [],[]
    for term in head["legacy_terms"]:
        coefficient = float.fromhex(term["coefficient_hex"])
        value = coefficient*h[term["index"]]
        if not math.isfinite(value):
            raise ValueError("Non-finite sparse product")
        values.append(value)
        errors.append(abs(F(value)-F(coefficient)*F(h[term["index"]])))
    for term in head["belief_terms"]:
        k = term["hypothesis"]
        coefficient = float.fromhex(term["coefficient_hex"])
        difference = q[2*k]-q[2*k+1]
        difference_error = abs(F(difference)-(F(q[2*k])-F(q[2*k+1])))
        value = coefficient*difference
        if not math.isfinite(value):
            raise ValueError("Non-finite sparse product")
        values.append(value)
        errors.append(abs(F(coefficient))*difference_error+abs(F(value)-F(coefficient)*F(difference)))
    if not values:
        return 0.,Fraction(0)
    result,error = values[0],errors[0]
    for value,local_error in zip(values[1:],errors[1:]):
        combined = result+value
        if not math.isfinite(combined):
            raise ValueError("Non-finite sparse sum")
        error += local_error+abs(F(combined)-(F(result)+F(value)))
        result = combined
    return result,error
