"""Prepare the original fixed 36-word inputs only; no M-step or expectation."""
import re
import struct

DECIMAL = re.compile(r"(?:0|-?[1-9][0-9]*)")

def numeric_inputs(document):
    if type(document) is not dict or document.get("schema") != "hepta.hia.em-shard-merge.numeric-cases.v1":
        raise ValueError("frozen EM-shard input schema required")
    cases = document.get("numeric_cases")
    if type(cases) is not list or len(cases) != 44:
        raise ValueError("exact 44 numeric cases required")
    identities, output = set(), []
    for case in cases:
        if type(case) is not dict or type(case.get("id")) is not str or not case["id"] or case["id"] in identities:
            raise ValueError("unique nonempty case identity required")
        identities.add(case["id"])
        words = case.get("words")
        if type(words) is not list or len(words) != 36:
            raise ValueError("thirty-six signed machine words required")
        parsed = []
        for word in words:
            if type(word) is not str or DECIMAL.fullmatch(word) is None:
                raise ValueError("canonical decimal input required")
            value = int(word)
            if not -(1 << 63) <= value < (1 << 63):
                raise ValueError("i64 input range")
            parsed.append(value)
        payload = struct.pack("<36q", *parsed)
        output.append({"id": case["id"], "input_i64": parsed, "input_hex": payload.hex()})
    return output
