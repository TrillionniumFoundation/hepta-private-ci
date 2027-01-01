"""One small, deterministic qualification of the exact statistical reference."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time

from reference import FrozenGate, PairedInterval, evaluate, logarithm_interval


def main():
    started = time.perf_counter()
    checks = []

    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)

    def rows(n, lower, upper=None):
        return [PairedInterval(f"synthetic-unit-{i}", lower, lower if upper is None else upper)
                for i in range(n)]

    def gate(n, t=1, k=1, margin=F(0)):
        return FrozenGate(t, k, n, F(1, 20), margin)

    check("exact_log_one", logarithm_interval(F(1)) == (F(0), F(0)))
    values = [F(1), F(2), F(40), F(560), F(3, 2), F(65535 * 65536 * 64 * 1000000)]
    for j, value in enumerate(values):
        previous = None
        for terms in (4, 12, 24):
            lo, hi = logarithm_interval(value, terms)
            if previous is not None:
                check(f"log_nested_{j}_{terms}", previous[0] <= lo <= hi <= previous[1])
            previous = (lo, hi)
            with localcontext() as c:
                c.prec = 100
                observed = (Decimal(value.numerator) / Decimal(value.denominator)).ln()
                a = Decimal(lo.numerator) / Decimal(lo.denominator)
                b = Decimal(hi.numerator) / Decimal(hi.denominator)
                check(f"decimal_crosscheck_{j}_{terms}", a <= observed <= b)

    check("zero_gain_rejected", not evaluate(gate(1280), rows(1280, F(0)))["numerical_inequality_accepts"])
    check("one_favorable_trial_insufficient", not evaluate(gate(1), rows(1, F(1)))["numerical_inequality_accepts"])
    check("large_fixed_positive_margin", evaluate(gate(256, margin=F(1, 10)), rows(256, F(1)))["numerical_inequality_accepts"])
    check("unknowns_not_zeroed", not evaluate(gate(256), rows(256, F(-1), F(1)))["numerical_inequality_accepts"])
    small = rows(1280, F(0))
    for i in range(11):
        small[i] = PairedInterval(f"synthetic-unit-{i}", F(1), F(1))
    check("eleven_net_wins_arithmetic_only", not evaluate(gate(1280, k=14), small)["numerical_inequality_accepts"])
    check("first_round_sixteen_wins", evaluate(gate(16), rows(16, F(1)))["numerical_inequality_accepts"])
    check("later_round_requires_more", not evaluate(gate(16, t=65535), rows(16, F(1)))["numerical_inequality_accepts"])
    check("alpha_partial_sum", sum((F(1, t * (t + 1)) for t in range(1, 65536)), F(0)) == 1 - F(1, 65536))
    check("normalization_not_authority", not evaluate(gate(16), rows(16, F(1)))["authorizes_adoption"])

    for name, rule, data in [
        ("duplicates", gate(2), [PairedInterval("same", F(1), F(1))] * 2),
        ("missing", gate(2), rows(1, F(1))),
        ("inverted", gate(1), [PairedInterval("a", F(1), F(0))]),
        ("outside_range", gate(1), [PairedInterval("a", F(-2), F(0))]),
        ("zero_round", gate(1, t=0), rows(1, F(0))),
        ("bad_alpha", FrozenGate(1, 1, 1, F(1), F(0)), rows(1, F(0))),
    ]:
        try:
            evaluate(rule, data)
        except ValueError:
            check("refuses_" + name, True)
        else:
            raise AssertionError("did not refuse " + name)

    root = Path(__file__).resolve().parent
    result = {
        "schema": "hepta.rsi-sequence-gate.reference-qualification.r0",
        "checks": len(checks), "passed": checks, "elapsed_seconds": time.perf_counter() - started,
        "input_kind": "deterministic synthetic arithmetic/validation fixtures, not actual agent evaluations",
        "new_agent_tasks": 0, "HIA_native_calls": 0, "adoptions": 0,
        "sources": {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                    for name in ("reference.py", "qualify.py")},
        "log_bound_proof": "positive rational atanh series and geometric remainder; Decimal is a finite diagnostic only",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
