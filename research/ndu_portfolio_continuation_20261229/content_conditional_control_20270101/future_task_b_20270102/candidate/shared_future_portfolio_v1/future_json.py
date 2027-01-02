"""Finite saved JSON with duplicate-key rejection."""
import json
import math


def strict_json(text):
    def finite_float(word):
        value = float(word)
        if not math.isfinite(value):
            raise ValueError("finite JSON floating number")
        return value
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate saved value key")
            result[key] = value
        return result
    return json.loads(text, object_pairs_hook=pairs, parse_float=finite_float,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("finite saved JSON")))


