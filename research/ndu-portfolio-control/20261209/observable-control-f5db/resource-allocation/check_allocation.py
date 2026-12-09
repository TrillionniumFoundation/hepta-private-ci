"""Independent exact KKT and perturbation checks; no neural calls or updates."""

from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import sys

from allocator import allocate


def require(condition, message):
    if not condition:
        raise ArithmeticError(message)


def objective(h, eta, a):
    return sum(x * y - z * y * y / 2 for x, z, y in zip(h, eta, a, strict=True))


def kkt(h, eta, capacity, result):
    a, price = result.rates, result.capacity_price
    require(all(v >= 0 for v in a) and sum(a) <= capacity, "Primal feasibility")
    require(price >= 0 and price * (capacity - sum(a)) == 0, "Capacity complementarity")
    for score, cost, rate in zip(h, eta, a, strict=True):
        marginal = score - cost * rate
        require(marginal == price if rate > 0 else marginal <= price, "Coordinate KKT")
    require(result.objective == objective(h, eta, a), "Objective readback")


def main(output):
    count = 0
    for h in itertools.product((F(-1), F(0), F(1, 2), F(2)), repeat=3):
        for eta in itertools.product((F(1, 2), F(1), F(2)), repeat=3):
            for capacity in (F(0), F(1, 2), F(1), F(2)):
                kkt(h, eta, capacity, allocate(h, eta, capacity))
                count += 1
    four_mode = allocate((F(2), F(1), F(3, 2), F(-1)),
                         (F(1), F(2), F(1, 2), F(1)), F(1))
    kkt((F(2), F(1), F(3, 2), F(-1)),
        (F(1), F(2), F(1, 2), F(1)), F(1), four_mode)
    perturbations = 0
    for h in itertools.product((F(-1, 2), F(1, 2), F(3, 2)), repeat=3):
        eta, capacity = (F(1), F(1, 2), F(2)), F(1)
        optimum = allocate(h, eta, capacity)
        for error in itertools.product((F(-1, 4), F(0), F(1, 4)), repeat=3):
            approximate = allocate(tuple(x + e for x, e in zip(h, error, strict=True)), eta, capacity)
            loss = optimum.objective - objective(h, eta, approximate.rates)
            require(0 <= loss <= 2 * capacity * max(map(abs, error)), "Score perturbation loss bound")
            squared = sum(e * (a - b) ** 2 / 2
                          for e, a, b in zip(eta, optimum.rates, approximate.rates, strict=True))
            require(squared <= loss, "Strong concavity bound")
            perturbations += 1
    # The same drift numbers produce different optimizers for time and asset exposure.
    time_scores = (F(7, 10), F(1, 2))
    asset = allocate((F(6, 5), F(1)), (F(1), F(1)), F(1))
    require(asset.rates == (F(3, 5), F(2, 5)), "Asset exposure witness")
    correct = time_scores[0]
    wrong = sum(s * a for s, a in zip(time_scores, asset.rates, strict=True))
    require(correct - wrong == F(2, 25), "Incorrect noise scaling loss")
    result = {
        "schema": "hepta.ndu.local-quadratic-resource-allocation.v1",
        "status": "passed",
        "exact_KKT_problems": count + 1,
        "exact_score_perturbation_checks": perturbations,
        "four_modality_example": {"rates": list(map(str, four_mode.rates)),
                                 "capacity_price": str(four_mode.capacity_price),
                                 "objective": str(four_mode.objective)},
        "time_vs_asset_witness": {"time_allocation": ["1", "0"],
                                 "incorrect_asset_allocation": list(map(str, asset.rates)),
                                 "true_time_objective_loss": str(correct - wrong)},
        "KKT_globality_scope": "only the supplied finite-dimensional concave quadratic at one state",
        "finite_checks_are_not_a_global_neural_control_proof": True,
        "measured_congestion_coefficients": False,
        "neural_calls": 0, "optimizer_updates": 0,
        "sources": {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                    for name in ("allocator.py", "check_allocation.py")}
    }
    with output.open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
