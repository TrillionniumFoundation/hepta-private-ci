"""Budgeted HIA control for [emit, text, audio, image, video] continuation values."""
from dataclasses import dataclass
from fractions import Fraction
from math import ceil, floor
from pathlib import Path

I64_MIN = -(1 << 63)
I64_MAX = (1 << 63) - 1
SCALE = 1 << 32
ARGS = ("remaining", "reserve", "query", "mask", "c1", "c2", "c3", "c4",
        "stop", "q1", "q2", "q3", "q4")


def source():
    """Generate Core assembly with checked subtractions on nonnegative operands."""
    params = ",".join(f"{k}:i64" for k in ARGS)
    lines = ["hia-asm.v1 hepta.hia.program.v8 ndu_interval_choice_v1",
             "exports(choose)",
             f"fn choose({params}) -> (i64) effects(trap) entry(entry)",
             f"block entry({params})"]

    def add(name, expr, kind="i64"):
        lines.append(f"  {name}:{kind} = {expr}")
        return name

    def flag(name, expr):
        return add(name, expr, "bool")

    for i in range(9):
        add(f"k{i}", 'const() {"value":' + str(i) + '}')
    add("maxmask", 'const() {"value":15}')
    add("bad", 'const() {"value":-1}')
    valid = flag("narrow", "compare.le(mask,maxmask)")
    for name in ARGS[:8]:
        flag(f"ok_{name}", f"compare.ge({name},k0)")
        valid = flag(f"valid_{name}", f"bool.and({valid},ok_{name})")
        if name in ("remaining", "reserve", "query"):
            add(f"safe_{name}", f"select(ok_{name},{name},k0)")
    flag("enough", "compare.ge(remaining,reserve)")
    flag("valid", f"bool.and({valid},enough)")
    add("excess", "int.sub.checked(safe_remaining,safe_reserve)")
    flag("afford", "compare.ge(excess,safe_query)")
    add("debit", "select(afford,safe_query,k0)")
    add("free", "int.sub.checked(excess,debit)")
    value, winner, live = "stop", "k0", "k0"
    for i in range(1, 5):
        bit = f"k{1 << (i - 1)}"
        add(f"present{i}", f"bit.and(mask,{bit})")
        flag(f"allowed{i}", f"compare.ne(present{i},k0)")
        flag(f"within{i}", f"compare.le(c{i},free)")
        flag(f"funded{i}", f"bool.and(afford,within{i})")
        flag(f"active{i}", f"bool.and(allowed{i},funded{i})")
        add(f"contribution{i}", f"select(active{i},{bit},k0)")
        live = add(f"live{i}", f"int.add.checked({live},contribution{i})")
        flag(f"better{i}", f"compare.gt(q{i},{value})")
        flag(f"accept{i}", f"bool.and(active{i},better{i})")
        value = add(f"value{i}", f"select(accept{i},q{i},{value})")
        winner = add(f"winner{i}", f"select(accept{i},k{i},{winner})")
    add("packed", f"int.mul.checked({live},k8)")
    add("raw", f"int.add.checked(packed,{winner})")
    add("answer", "select(valid,raw,bad)")
    return ("\n".join(lines + ["  ret(answer)", "end"]) + "\n").encode("ascii")


def checked(call, row):
    """Check the ABI before ctypes can silently truncate or wrap an integer."""
    if (len(row) != len(ARGS)
            or any(type(x) is not int or not I64_MIN <= x <= I64_MAX for x in row)):
        raise ValueError("expected 13 signed 64-bit integers")
    code = call(*row)
    if code < 0:
        raise ValueError("invalid ledger, action mask or unfunded emission")
    live, action = divmod(code, 8)
    if live > 15 or action > 4 or (action and not live & (1 << (action - 1))):
        raise ValueError("invalid HIA response")
    return live, action


def bounds(estimates, radii):
    """Exact outward rounding relative to supplied ints or finite binary64s."""
    if len(estimates) != 5 or len(radii) != 5:
        raise ValueError("expected five estimates and radii")
    result = []
    for i, (x, r) in enumerate(zip(estimates, radii)):
        if type(x) not in (int, float) or type(r) not in (int, float) or r < 0:
            raise ValueError("invalid center or radius")
        try:
            center, radius = Fraction(x), Fraction(r)
        except (ValueError, OverflowError) as e:
            raise ValueError("nonfinite center or radius") from e
        point = ceil((center + radius) * SCALE) if i == 0 else floor((center - radius) * SCALE)
        if not I64_MIN <= point <= I64_MAX:
            raise ValueError("bound outside Q32 range")
        result.append(point)
    return tuple(result)


@dataclass(frozen=True)
class Decision:
    live: int
    action: int
    queried: bool
    debited: int
    remaining: int


def decide(call, remaining, reserve, query, mask, costs, critic):
    """First check feasibility, then request (five Q values, five error radii).

    Return an intended debit, including emission on action 0. The executor owns
    state transitions and accounting on failures, including failed paid queries.
    """
    ledger = (remaining, reserve, query, mask, *costs)
    live, _ = checked(call, (*ledger, 0, 0, 0, 0, 0))
    if not live:
        return Decision(0, 0, False, reserve, remaining - reserve)
    scores = bounds(*critic(live))
    actual, action = checked(call, (*ledger, *scores))
    if actual != live:
        raise ValueError("eligibility changed for same ledger")
    paid = query + (ledger[3 + action] if action else reserve)
    if paid > remaining or (action and paid + reserve > remaining):
        raise ValueError("unfunded action")
    return Decision(live, action, True, paid, remaining - paid)


if __name__ == "__main__":
    Path(__file__).with_name("choose.hepta").write_bytes(source())
