"""Frozen small sources and finite arguments. No solver/native call here."""
from pathlib import Path

COUNTS = (0, 1, 9, 16, 31)
LOW_WORDS = (0, 1, 2, 255, (1 << 31) - 1, 1 << 31, (1 << 32) - 2, (1 << 32) - 1)
MUL_WORDS = (0, 1, 2, 1 << 31, (1 << 32) - 1, 1 << 32, 1 << 63, (1 << 64) - 1)

def shift_source(count, *, typ="u32", dynamic=False, schema=6):
    name = "shr_" + str(count)
    signature = "x:" + typ + (",count:" + typ if dynamic else "")
    const = "" if dynamic else '  count:' + typ + ' = const() {"value":' + str(count) + '}\n'
    return (f"hia-asm.v1 hepta.hia.program.v{schema} {name}\nexports({name})\n"
        f"fn {name}({signature}) -> ({typ}) effects(trap) entry(entry)\n"
        f"block entry({signature})\n" + const +
        f"  y:{typ} = int.shr.checked(x,count)\n  ret(y)\nend\n")

def multiplication_source():
    return """hia-asm.v1 hepta.hia.program.v6 multiply_u64
exports(multiply_u64)
fn multiply_u64(x:u64,y:u64) -> (u64) effects() entry(entry)
block entry(x:u64,y:u64)
  result:u64 = int.mul.wrap(x,y)
  ret(result)
end
"""

def positive_sources(root):
    rows = [("multiply_u64", multiplication_source(), 2, "u64")]
    rows.extend(("shr_" + str(c), shift_source(c), 1, "u32") for c in COUNTS)
    rows.append(("risk_budget_general",
        (Path(root) / "risk_budget_general.hia").read_text(), 5, "u32"))
    return tuple(rows)

def finite_arguments(name):
    if name == "multiply_u64":
        return tuple((x, y) for x in MUL_WORDS for y in MUL_WORDS)
    if name.startswith("shr_"):
        return tuple((high | low,) for high in (0, 0xA5A5A5A500000000)
                     for low in LOW_WORDS)
    raise ValueError("gate arguments are taken from the pinned original matrix")

def expected_probe(name, args):
    if name == "multiply_u64":
        return (args[0] * args[1]) & ((1 << 64) - 1)
    return (args[0] & ((1 << 32) - 1)) >> int(name[4:])

def source_refusals():
    # Old v3 requires Core v9. Do not let its schema gate stand in for opcode rejection.
    rows = [("old_profile_" + str(v), shift_source(9, schema=9 if v == 3 else 6), v)
            for v in (1, 2, 3)]
    rows.extend(("bad_count_" + str(c), shift_source(c), 4)
                for c in (32, 33, (1 << 32) - 1))
    rows.append(("dynamic_count", shift_source(9, dynamic=True), 4))
    rows.append(("wrong_width", shift_source(9, typ="u64"), 4))
    return tuple(rows)

def decoder_refusals():
    return (
        ("old_decoder", bytes.fromhex("48d3e8c3"), False),
        ("arithmetic_shift", bytes.fromhex("48d3f8c3"), True),
        ("left_shift", bytes.fromhex("48d3e0c3"), True),
        ("narrow_shift", bytes.fromhex("d3e8c3"), True),
        ("other_destination", bytes.fromhex("48d3e9c3"), True),
        ("memory_operand", bytes.fromhex("48d328c3"), True),
        ("other_rex", bytes.fromhex("49d3e8c3"), True),
    )
