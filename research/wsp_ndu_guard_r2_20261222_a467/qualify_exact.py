"""Exact finite qualification of score anchoring and common-eta risk guards."""
from fractions import Fraction as F
from itertools import product, combinations_with_replacement
from pathlib import Path
import hashlib
import json
import time

ROOT = Path(__file__).resolve().parent


def firstmax(scores):
    return max(range(len(scores)), key=lambda i: scores[i])


def cvar(pmf, beta):
    left, total = beta, F(0)
    for loss, mass in sorted(pmf.items(), reverse=True):
        taken = min(left, mass)
        total += loss * taken
        left -= taken
        if not left:
            return total / beta
    raise AssertionError("PMF lacks tail mass")


def hinge(pmf, eta):
    return sum(p * max(F(0), loss - eta) for loss, p in pmf.items())


def eta_min(pmf, beta):
    return min(pmf, key=lambda x: x + hinge(pmf, x) / beta)


def main():
    wall, cpu = time.monotonic(), time.process_time()
    counts = {"anchored_score_cases": 0, "feasible_dominance_cases": 0,
              "parent_feasibility_cases": 0, "cvar_hinge_identities": 0,
              "common_eta_pairs": 0, "ndu_pairs": 0}
    grid = tuple(map(F, (-1, 0, 1)))
    for base in product(grid, repeat=3):
        a0 = firstmax(base)
        for other_adv in product(grid, repeat=2):
            advantage, cursor = [], iter(other_adv)
            for i in range(3):
                advantage.append(F(0) if i == a0 else next(cursor))
            for edit_bits in range(8):
                editable = {i for i in range(3) if edit_bits & (1 << i)}
                for alpha in (F(1, 4), F(1, 2), F(1)):
                    child = [base[i] + alpha * (base[a0] + advantage[i] - base[i])
                             if i in editable else base[i] for i in range(3)]
                    chosen = firstmax(child)
                    assert advantage[chosen] >= 0
                    assert chosen == a0 or chosen in editable
                    counts["anchored_score_cases"] += 1
            bad = [i for i in range(3) if advantage[i] < 0]
            def feasible(scores):
                for b in bad:
                    margin = min(F(1, 4), (base[a0] - base[b]) / 2) if b < a0 else F(0)
                    if b < a0:
                        assert margin > 0
                    if scores[a0] - scores[b] < margin:
                        return False
                return True
            assert feasible(base)
            counts["parent_feasibility_cases"] += 1
            for child in product(grid, repeat=3):
                if feasible(child):
                    assert advantage[firstmax(child)] >= 0
                    counts["feasible_dominance_cases"] += 1
    counterexamples = []
    for k in (4, 16, 64, 256):
        epsilon = F(1, 2 ** k)
        base, changed = [epsilon / 2, F(0)], [-epsilon / 2, F(0)]
        assert firstmax(base) == 0 and firstmax(changed) == 1
        counterexamples.append({"epsilon": str(epsilon), "value_drop": "1",
                                "frozen_terminal_selected": True})
    pmfs = []
    for atoms in combinations_with_replacement(range(-2, 3), 4):
        pmf = {F(x): F(atoms.count(x), 4) for x in set(atoms)}
        assert sum(pmf.values()) == 1
        pmfs.append(pmf)
    for beta in (F(1, 20), F(1, 4), F(1, 2)):
        for parent in pmfs:
            eta0 = eta_min(parent, beta)
            risk0 = cvar(parent, beta)
            hinge0 = hinge(parent, eta0)
            assert risk0 == eta0 + hinge0 / beta
            counts["cvar_hinge_identities"] += 1
            for child in pmfs:
                risk1, hinge1 = cvar(child, beta), hinge(child, eta0)
                assert risk1 <= eta0 + hinge1 / beta
                if hinge1 <= hinge0:
                    assert risk1 <= risk0
                counts["common_eta_pairs"] += 1
                if beta != F(1, 20):
                    continue
                mean0 = -sum(x * p for x, p in parent.items())
                mean1 = -sum(x * p for x, p in child.items())
                for kappa, price in product((F(0), F(1, 4), F(1), F(4)), (F(0), F(1, 100))):
                    delta_surrogate = mean1 - mean0 - price - kappa * (hinge1 - hinge0) / beta
                    delta_actual = mean1 - mean0 - price - kappa * (risk1 - risk0)
                    assert delta_actual >= delta_surrogate
                    if delta_surrogate >= 0:
                        assert delta_actual >= 0
                    counts["ndu_pairs"] += 1
    result = {"status": "passed", "counts": counts, "approximation_counterexamples": counterexamples,
              "model_forwards": 0, "training_steps": 0, "actual_checkpoint_improvement_claimed": False,
              "arithmetic": "fractions.Fraction", "CPU_seconds": time.process_time() - cpu,
              "wall_seconds": time.monotonic() - wall,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "mathematics_sha256": hashlib.sha256((ROOT / "MATHEMATICS.zh.md").read_bytes()).hexdigest()}
    with (ROOT / "EXACT_QUALIFICATION.json").open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
