"""Independent strict reader for typed originals; imported only after seal."""
from dataclasses import dataclass
from fractions import Fraction
from time import monotonic_ns

from .q_contract import CHECK_STEPS_PER_CASE, REFERENCE_BITS
from .q_schema import ENUM_CLASS, ENUM_VALUES, SCHEMAS

@dataclass(frozen=True, slots=True)
class Record:
    class_name: str
    fields: dict

@dataclass(frozen=True, slots=True)
class EnumValue:
    class_name: str
    value: str

class Budget:
    def __init__(self, clock, deadline):
        self.clock, self.deadline = clock, deadline
        self.steps = 0
        self.maximum_integer_bits = 0

    def step(self):
        self.clock.check()
        self.steps += 1
        if self.steps > CHECK_STEPS_PER_CASE or monotonic_ns() >= self.deadline:
            raise TimeoutError("independent checker bound")

    def require(self, value, message):
        self.step()
        if value is not True:
            raise AssertionError(message)

    def integer(self, value, bits=REFERENCE_BITS):
        self.step()
        self.require(type(value) is int and value.bit_length() <= bits, "reference integer bound")
        self.maximum_integer_bits = max(self.maximum_integer_bits, value.bit_length())
        return value

def decimal(text, budget, signed=True):
    budget.require(type(text) is str and 1 <= len(text) <= 80, "integer text length")
    negative = text.startswith("-")
    digits = text[1:] if negative else text
    budget.require(bool(digits) and all("0" <= c <= "9" for c in digits), "integer text syntax")
    budget.require((signed or not negative) and (digits == "0" or not digits.startswith("0")),
                   "canonical integer text")
    value = int(text)
    budget.require(str(value) == text and value.bit_length() <= 256, "integer text bound")
    return value

def decode(value, budget, depth=0):
    budget.step()
    budget.require(depth <= 24 and type(value) is dict and type(value.get("t")) is str,
                   "typed node")
    tag = value["t"]
    keys = {
        "none": {"t"}, "bool": {"t", "v"}, "int": {"t", "v"},
        "str": {"t", "v"}, "bytes": {"t", "hex"}, "fraction": {"t", "n", "d"},
        "tuple": {"t", "v"}, "list": {"t", "v"}, "dict": {"t", "v"},
        "enum": {"t", "c", "v"}, "dataclass": {"t", "c", "f"},
    }
    budget.require(tag in keys and set(value) == keys[tag], "typed exact fields")
    if tag == "none":
        return None
    if tag == "bool":
        budget.require(type(value["v"]) is bool, "boolean type")
        return value["v"]
    if tag == "int":
        return decimal(value["v"], budget)
    if tag == "str":
        budget.require(type(value["v"]) is str and len(value["v"]) <= 65536, "text cap")
        return value["v"]
    if tag == "bytes":
        text = value["hex"]
        budget.require(type(text) is str and len(text) <= 65536 and len(text) % 2 == 0
                       and all(c in "0123456789abcdef" for c in text), "hex encoding")
        return bytes.fromhex(text)
    if tag == "fraction":
        n, d = decimal(value["n"], budget), decimal(value["d"], budget, False)
        budget.require(d > 0, "fraction denominator")
        result = Fraction(n, d)
        budget.require((result.numerator, result.denominator) == (n, d), "canonical fraction")
        return result
    if tag in ("tuple", "list"):
        budget.require(type(value["v"]) is list and len(value["v"]) <= 256, "sequence cap")
        result = [decode(x, budget, depth + 1) for x in value["v"]]
        return tuple(result) if tag == "tuple" else result
    if tag == "enum":
        budget.require(value["c"] == ENUM_CLASS and value["v"] in ENUM_VALUES, "enum domain")
        return EnumValue(value["c"], value["v"])
    if tag == "dict":
        rows = value["v"]
        budget.require(type(rows) is list and len(rows) <= 32, "mapping cap")
        budget.require(all(type(r) is list and len(r) == 2 and type(r[0]) is str for r in rows),
                       "mapping rows")
        names = [r[0] for r in rows]
        budget.require(names == sorted(set(names)), "mapping names")
        return {k: decode(v, budget, depth + 1) for k, v in rows}
    name, rows = value["c"], value["f"]
    budget.require(type(name) is str and name in SCHEMAS and type(rows) is list, "record type")
    budget.require(all(type(r) is list and len(r) == 2 for r in rows), "record fields")
    budget.require(tuple(r[0] for r in rows) == SCHEMAS[name], "record exact layout")
    return Record(name, {key: decode(item, budget, depth + 1) for key, item in rows})

def record(value, class_name, budget):
    budget.require(type(value) is Record and value.class_name == class_name, "nominal record name")
    return value.fields
