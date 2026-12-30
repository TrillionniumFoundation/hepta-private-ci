"""Exact retained JSON parser; append/framing writer deliberately absent."""
import json,math
import n4_fraction

def parse_json(raw):
    def reject(value):
        raise ValueError("Nonstandard JSON number: " + value)
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("Duplicate JSON field")
            out[key] = value
        return out
    result = json.loads(raw, parse_constant=reject, object_pairs_hook=pairs)
    def validate(value, depth=0):
        if depth > 256:
            raise ValueError("Decoded metadata recursion bound")
        if type(value) is float and not math.isfinite(value):
            raise ValueError("Nonfinite decoded JSON number")
        if type(value) is dict:
            if set(value) == n4_fraction.FIELDS:
                n4_fraction.decode(value)
            for item in value.values(): validate(item, depth + 1)
        elif type(value) is list:
            for item in value: validate(item, depth + 1)
    validate(result)
    return result
