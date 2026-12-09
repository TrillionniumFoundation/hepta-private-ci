"""Exact component checks for an independent-prefix-cluster U-statistic."""

from fractions import Fraction as F
from itertools import product
from pathlib import Path
import hashlib
import json
import sys

from cluster_risk import evaluate


def run(output):
    checks, counterexample = 0, None
    for probability in (F(1, 4), F(1, 2), F(3, 4)):
        for target in (F(0), F(1, 4), F(1, 2), F(3, 4), F(1)):
            mean, naive = F(0), F(0)
            for bits in product(range(2), repeat=2):
                mass = F(1)
                for bit in bits:
                    mass *= probability if bit else 1 - probability
                clusters = tuple(tuple((i, j) for j in range(2)) for i in range(2))
                value = {identity: bits[i] for i, cluster in enumerate(clusters) for identity in cluster}
                def pair(a, b):
                    k = F(value[a] == value[b])
                    return k, k
                def pq(a):
                    k = target if value[a] else 1 - target
                    return k, k
                qq = target * target + (1 - target) ** 2
                certificate = evaluate(clusters, pair, pq, (qq, qq))
                lower, upper = map(F, certificate["risk_interval"])
                assert lower == upper
                mean += mass * lower
                all_leaves = list(value)
                pp_wrong = sum(pair(all_leaves[i], all_leaves[j])[0] for i in range(4) for j in range(i + 1, 4)) / 6
                pq_wrong = sum(pq(identity)[0] for identity in all_leaves) / 4
                naive += mass * (pp_wrong - 2 * pq_wrong + qq)
                checks += 1
            expected = 2 * (probability - target) ** 2
            assert mean == expected
            assert naive - mean == 2 * probability * (1 - probability) / 3
            if probability == target == F(3, 4):
                assert naive == F(1, 8) and mean == 0
                counterexample = dict(correct_cluster_risk=str(mean), incorrect_leaf_ustatistic=str(naive),
                                      true_single_path_risk=str(expected), independent_clusters=2, dependent_leaves=4)
    result = dict(passed=True, exact_finite_world_evaluations=checks, counterexample=counterexample,
                  scope="A new estimator interface checked on a finite law; no new neural data or gradients",
                  source_sha256={name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                 for name in ("verify_clusters.py", "cluster_risk.py")},
                  neural_paths=0, optimizer_updates=0)
    with Path(output).open("x") as handle:
        json.dump(result, handle, sort_keys=True, indent=2)
        handle.write("\n")
    print(json.dumps(dict(passed=True, exact_world_evaluations=checks, counterexample=counterexample)))


if __name__ == "__main__":
    run(sys.argv[1])
