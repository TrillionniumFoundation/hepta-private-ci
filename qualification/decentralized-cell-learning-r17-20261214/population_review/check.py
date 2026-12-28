"""Exact family-error arithmetic; does not execute Direct or any model."""

from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    alpha, comparisons, cost = F(1, 20), 16, F(1, 4)
    optimum_q = 1 / (2 * (1 - cost))
    optimum_p = 1 - (1 - cost) * optimum_q
    bound = 1 / (4 * (1 - cost))
    require((optimum_q, optimum_p, bound) == (F(2, 3), F(1, 2), F(1, 3)), "null maximum")
    for i in range(61):
        q = F(i, 60)
        value = q * (1 - (1 - cost) * q)
        require(value == bound - (1 - cost) * (q - optimum_q) ** 2, "square identity")
    rows = []
    for n in range(1, 13):
        pair = bound ** n
        family = min(F(1), comparisons * pair)
        rows.append({"n_per_batch": n, "per_pair_bound": str(pair),
                     "family_false_positive_bound": str(family), "passes": family <= alpha})
    first = next(row["n_per_batch"] for row in rows if row["passes"])
    require(first == 6, "wrong Bonferroni threshold")
    require(F(16, 243) > alpha >= F(16, 729), "five/six boundary")
    root = Path(__file__).resolve().parent
    result = {"passed": True, "alpha": str(alpha), "preregistered_comparisons": comparisons,
              "alpha_per_pair": str(alpha / comparisons), "first_n_for_simple_bonferroni": first,
              "square_identity_grid_points": 61, "rows": rows,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "protocol_sha256": hashlib.sha256((root / "PROTOCOL.md").read_bytes()).hexdigest(),
              "scope": "Prospective fixed-family mathematical bound only; no retrospective archive claim."}
    with (root / "results.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
