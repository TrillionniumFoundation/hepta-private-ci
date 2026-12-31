"""Exact rational counterexample and local error-bound checks, without native calls."""
from fractions import Fraction as F
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import sys


def floor(x):
    return x.numerator // x.denominator


def verify():
    Q = 1 << 30
    q = [Q // 2, Q // 2]
    plus = minus = 0
    first_zero = None
    certificate = F(0)
    trace = []
    for cursor in range(49):
        positive = cursor < 24
        plus += int(positive)
        minus += int(not positive)
        emission = [F(3, 4), F(1, 4)] if positive else [F(1, 4), F(3, 4)]
        old_mass = sum(q)
        # h=0 makes the prediction floor exact, including the first-step skip.
        unrounded = [x * l for x, l in zip(q, emission)]
        U = sum(unrounded)
        rounded = [floor(x) for x in unrounded]
        N = sum(rounded)
        assert U > 0 and N > 0
        emission_deficit = U - N
        qnew = [floor(F(Q * x, N)) for x in rounded]
        new_mass = sum(qnew)
        final_deficit = Q - new_mass
        native = [F(x, new_mass) for x in qnew]
        exact_same_input = [x / U for x in unrounded]
        local_error = sum(abs(a - b) for a, b in zip(native, exact_same_input))
        local_bound = 2 * emission_deficit / U + F(2 * final_deficit, Q)
        assert local_error <= local_bound
        certificate = min(F(2), 3 * certificate + local_bound)
        odds = F(3) ** (plus - minus)
        ideal = [odds / (1 + odds), 1 / (1 + odds)]
        actual_error = sum(abs(a - b) for a, b in zip(native, ideal))
        assert actual_error <= certificate
        assert 0 <= final_deficit < 2 and Q - 2 < new_mass <= Q
        q = qnew
        if first_zero is None and any(x == 0 for x in q):
            first_zero = cursor + 1
        if cursor + 1 in (18, 19, 24, 25, 48, 49):
            trace.append(dict(step=cursor + 1, plus=plus, minus=minus, words=q,
                mass=new_mass, old_mass=old_mass, normalized_plus=str(native[0]),
                ideal_plus=str(ideal[0]), l1_error=str(actual_error),
                local_error=str(local_error), local_bound=str(local_bound),
                propagated_certificate=str(certificate)))
    assert first_zero == 19
    assert ideal == [F(1, 4), F(3, 4)] and native == [F(1), F(0)]
    assert actual_error == F(3, 2)
    regret = max(ideal) - ideal[0]
    assert regret == F(1, 2)
    here = Path(__file__).resolve().parent
    return dict(schema="hepta.q30-ndu-mathematical-counterexample.v1",
        created_utc=datetime.now(timezone.utc).isoformat(),
        interpretation="exact rational recurrence, not a native execution or scientific panel",
        model="K=1, h=0, p=3/4, equal prior", observations="24 plus then25 minus",
        first_zero_step=first_zero, final_ideal_positive="1/4",
        final_normalized_integer_positive="1", final_l1_error="3/2",
        canonical_terminal_ideal_regret="1/2", trace=trace,
        all_49_local_error_bounds_verified=True,
        all_49_propagated_bounds_verified=True,
        native_calls=0, new_scientific_samples=0, model_weight_changes=0,
        source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                       for p in (here / "verify.py", here / "ERROR_CONTRACT.md")})


if __name__ == "__main__":
    result = verify()
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in result.items()
                      if key not in ("trace", "source_sha256")}, sort_keys=True))
