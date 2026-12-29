"""Check real-arithmetic score bounds using exact rationals of saved F64 values."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "run_v1"
ROLES = ("Representation", "MemoryRead", "Predictor", "Value", "Decision",
         "Evaluator", "Planner", "Router", "ActionProposal", "Plasticity", "Communication")


def rational(value):
    return Fraction.from_float(float(value))


def interval(row, domain):
    lower = upper = Fraction(0)
    for value, (lo, hi) in zip(row, domain, strict=True):
        value = rational(value)
        lo, hi = Fraction(lo), Fraction(hi)
        lower += min(value * lo, value * hi)
        upper += max(value * lo, value * hi)
    return lower, upper


results = []
for directory, target, domain, guaranteed in (
        ("freshness-model", 2, [(1, 1)] + [(0, 1)] * 25 + [(1, 1)], Fraction(59, 100)),
        ("timing-model", 1, [(1, 1)] + [(0, 1)] * 25 + [(0, 1), (1, 1)], Fraction(49, 100))):
    path = RUN / directory / "weights.npy"
    weights = np.load(path, allow_pickle=False)
    roles = []
    for role in ("Decision", "ActionProposal"):
        bounds = [interval(row, domain) for row in weights[ROLES.index(role)]]
        margin = bounds[target][0] - max(upper for index, (_lower, upper) in enumerate(bounds) if index != target)
        assert margin > guaranteed
        roles.append(dict(role=role, exact_margin_numerator=margin.numerator,
                          exact_margin_denominator=margin.denominator,
                          nearest_float_margin=float(margin), guaranteed_strict_margin=str(guaranteed)))
    results.append(dict(model=directory, weights_file_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        per_role=roles))
output = dict(
    schema="hepta.hcsn.feature-growth-exact-affine-bounds.v1",
    passed=True, arithmetic="exact Fraction of every actual binary64 coefficient",
    verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    result_scope="all feature vectors in the declared real box; budget guard separately retained",
    numerical_limit="This is not a machine-code refinement proof. Runtime behavior has separate finite tests.",
    models=results)
with (RUN / "exact_bounds.json").open("x") as stream:
    json.dump(output, stream, indent=2)
    stream.write("\n")
print(json.dumps(output, indent=2))

