"""Bounded signed two-successor Bellman choice and MP1 decision transport.

Each successor term is already weighted by its conditional probability. The
controller maximizes, so negate loss contributions. Mapping a winning action to
MP1's unit indicator is local to transport. Back up the original value.
"""

from fractions import Fraction
import math
from pathlib import Path

from mp1 import BUDGET, INIT, LIMIT, REFINE, Trace

BOUND = 1 << 53
FLOOR = -2 * BOUND - 1
RESERVES = tuple(BUDGET - INIT - i * REFINE for i in range(LIMIT + 1))


def source() -> bytes:
    """Generate the checked integer kernel used by check_hia_choice.py."""
    args = ",".join(f"{x}:i64" for x in ["depth", "cash", "mask", "stop"] +
                    [f"{k}{i}" for i in range(1, 5) for k in ("x", "y")])
    lines = ["hia-asm.v1 hepta.hia.program.v8 ndu_pair_choice_v1", "exports(pair_choice)",
             f"fn pair_choice({args}) -> (i64) effects(trap) entry(entry)", f"block entry({args})"]

    def add(name, op, kind="i64"):
        lines.append(f"  {name}:{kind} = {op}")
        return name

    def const(name, value):
        return add(name, 'const() {"value":' + str(value) + '}')

    def check(name, op):
        return add(name, op, "bool")

    for name, value in (("err", -1), ("lo", -BOUND), ("hi", BOUND),
                        ("floor", FLOOR), ("zero", 0), ("base", 8), ("allbits", 15)):
        const(name, value)
    for i, reserve in enumerate(RESERVES):
        const(f"d{i}", i)
        const(f"budget{i}", reserve)
        check(f"depth{i}", f"compare.eq(depth,d{i})")
        check(f"cash{i}", f"compare.eq(cash,budget{i})")
        check(f"valid{i}", f"bool.and(depth{i},cash{i})")
    check("early", "bool.or(valid0,valid1)")
    check("low", "compare.ge(mask,zero)")
    check("high", "compare.le(mask,allbits)")
    check("legal", "bool.and(low,high)")
    check("fresh", "bool.and(early,legal)")
    check("empty", "compare.eq(mask,zero)")
    check("final", "bool.and(valid2,empty)")
    valid = check("profile", "bool.or(fresh,final)")

    def bounded(key, valid, active=None):
        check(f"ge{key}", f"compare.ge({key},lo)")
        check(f"le{key}", f"compare.le({key},hi)")
        ok = check(f"bound{key}", f"bool.and(ge{key},le{key})")
        add(f"safe{key}", f"select({ok},{key},zero)")
        if active:
            check(f"iszero{key}", f"compare.eq({key},zero)")
            check(f"fits{key}", f"bool.or({active},iszero{key})")
            ok = check(f"legal{key}", f"bool.and({ok},fits{key})")
        return check(f"ok{key}", f"bool.and({valid},{ok})")

    valid = bounded("stop", valid)
    best, second, winner = "safestop", "floor", "zero"
    for i in range(1, 5):
        const(f"id{i}", i)
        const(f"bit{i}", 1 << (i - 1))
        add(f"masked{i}", f"bit.and(mask,bit{i})")
        active = check(f"enabled{i}", f"compare.ne(masked{i},zero)")
        valid = bounded(f"x{i}", valid, active)
        valid = bounded(f"y{i}", valid, active)
        add(f"sum{i}", f"int.add.checked(safex{i},safey{i})")
        add(f"value{i}", f"select({active},sum{i},floor)")
        check(f"wins{i}", f"compare.gt(value{i},{best})")
        check(f"next{i}", f"compare.gt(value{i},{second})")
        add(f"max{i}", f"select(next{i},value{i},{second})")
        second = add(f"second{i}", f"select(wins{i},{best},max{i})")
        best = add(f"best{i}", f"select(wins{i},value{i},{best})")
        winner = add(f"winner{i}", f"select(wins{i},id{i},{winner})")
    add("gap", f"int.sub.checked({best},{second})")
    add("packed", "int.mul.checked(gap,base)")
    add("raw", f"int.add.checked(packed,{winner})")
    add("result", f"select({valid},raw,err)")
    return ("\n".join(lines + ["  ret(result)", "end"]) + "\n").encode("ascii")


def step(row):
    """Independent integer specification. Invalid profiles return -1."""
    d, remaining, mask, stop, *children = row
    if not (0 <= d <= LIMIT and remaining == RESERVES[d] and 0 <= mask <= 15
            and (d < LIMIT or not mask) and all(abs(x) <= BOUND for x in row[3:])):
        return -1
    values = [(stop, 0), (FLOOR, 0)]
    for i, (x, y) in enumerate(zip(children[::2], children[1::2])):
        if mask & (1 << i):
            values.append((x + y, i + 1))
        elif x or y:
            return -1
    values.sort(key=lambda v: -v[0])
    return (values[0][0] - values[1][0]) * 8 + values[0][1]


def decide(call, depth, remaining, stop, branches):
    """Return (argmax, used_exact_fallback) for up to four feasible branches.

    The guarantee refers to the mathematical sum of the supplied binary64
    terms, including cases in which adding finite terms in binary64 overflows.
    """
    if (type(depth) is not int or type(remaining) is not int or
            not 0 <= depth <= LIMIT or remaining != RESERVES[depth]):
        raise ValueError("invalid MP1 depth or budget")
    if len(branches) != 4 or any(p is not None and len(p) != 2 for p in branches):
        raise ValueError("four pairs or disabled actions required")
    mask = sum(1 << i for i, p in enumerate(branches) if p is not None)
    if depth == LIMIT and mask:
        raise ValueError("no refinements at terminal depth")
    values = [float(stop)]
    for p in branches:
        values.extend((0., 0.) if p is None else map(float, p))
    if not all(map(math.isfinite, values)):
        raise ValueError("finite binary64 inputs required")
    # Exact exponent shifts near all relevant integer half-grid points.
    shift = 53 - math.frexp(max(map(abs, values)))[1]
    row = [depth, remaining, mask, *(round(math.ldexp(x, shift)) for x in values)]
    packed = call(row)
    if packed < 0:
        raise ValueError("HIA rejected MP1 candidates")
    gap, index = divmod(packed, 8)
    if index > 4 or (index and not mask & (1 << (index - 1))):
        raise ValueError("illegal kernel choice")
    if gap > 2:
        return index, False
    # Subnormal terms, true ties and cancellation are handled without float sums.
    exact = {0: Fraction(values[0])}
    for i in range(4):
        if mask & (1 << i):
            exact[i + 1] = Fraction(values[1 + 2*i]) + Fraction(values[2 + 2*i])
    return max(exact, key=exact.get), True


def select(call, trace: Trace, stop, branches):
    """Transport a decision to the ADAPTIVE session, without sharing value units."""
    index, fallback = decide(call, sum(trace.counts), trace.remaining, stop, branches)
    if trace.choose([int(i == index) for i in range(5)]) != index:
        raise ValueError("MP1 disagrees with transported decision")
    return index, fallback


if __name__ == "__main__":
    Path(__file__).with_name("pair_choice.hia").write_bytes(source())
