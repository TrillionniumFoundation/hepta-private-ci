"""Synthetic matched-row comparisons. No old-to-new drift bound or external inputs."""
import json
import random
from collections import Counter

if __package__:
    from .graph_cert_checks import paired, blind_four, sparse
else:
    from graph_cert_checks import paired, blind_four, sparse


def swap(band, a, c):
    assert c-a >= 7
    return (band - {(a, a+1), (c, c+1)}) | {(a, c), (a+1, c+1)}


def relabel(edges, labels):
    return {tuple(sorted((labels[x-1], labels[y-1]))) for x, y in edges}


def banded(n):
    return {(i, j) for i in range(1, n+1) for j in range(i+1, min(i+6, n+1))}


def compare(n, prior, truth):
    records = paired(n, prior, truth)
    rows = len(records["static"][0].calls)
    metrics = {}
    for method, (probe, routes) in records.items():
        metrics[method] = {
            "sums": sum(probe.calls.values()), "payload_bits": probe.bits,
            "orders": dict(sorted(Counter(probe.calls.values()).items())),
            "routes": routes,
        }
    return dict(n=n, new_edges=len(truth), flips=len(prior ^ truth),
                queried_rows_all_methods=rows, methods=metrics)


def batch(cases):
    sums = {}
    for name in cases[0]["methods"]:
        counts = [case["methods"][name]["sums"] for case in cases]
        sums[name] = dict(total=sum(counts), minimum=min(counts), maximum=max(counts),
                          payload_bits=sum(case["methods"][name]["payload_bits"] for case in cases))
    return dict(count=len(cases), degree_scalars=sum(c["n"] for c in cases),
                queried_rows_all_methods=sum(c["queried_rows_all_methods"] for c in cases),
                methods=sums)


def main():
    n = 256
    prior = banded(n)
    truth = swap(prior, 61, 162)
    rng = random.Random(531)
    cases = []
    # Repeat the same adjacent pair switch distribution as graph_delta_bench.py.
    for _ in range(48):
        a, c = sorted(rng.sample(range(1, n), 2))
        while c-a < 7:
            a, c = sorted(rng.sample(range(1, n), 2))
        cases.append(compare(n, prior, swap(prior, a, c)))
    labels = list(range(1, n+1))
    rng = random.Random(1774)
    rng.shuffle(labels)
    old_random = relabel(prior, labels)
    new_random = relabel(truth, labels)
    scenarios = {
        "band_same": compare(n, prior, prior),
        "band_switch": compare(n, prior, truth),
        "band_wrong_old": compare(n, old_random, truth),
        "permuted_band_same": compare(n, old_random, old_random),
        "permuted_band_switch": compare(n, old_random, new_random),
        "matching_same": compare(n, {(i,i+1) for i in range(1,n,2)},
                                {(i,i+1) for i in range(1,n,2)}),
        "four_moment_collision": compare(*blind_four())
    }
    rng = random.Random(38013)
    samples = [compare(96, sparse(96, rng), sparse(96, rng)) for _ in range(24)]
    assert scenarios["band_switch"]["methods"]["exact"] == scenarios["band_wrong_old"]["methods"]["exact"]
    return dict(fully_synthetic=True, untrusted_prior=True,
                paired_band_256_switch_seed531=batch(cases),
                independent_sparse_96_seed38013=batch(samples),
                scenarios=scenarios)


if __name__ == "__main__":
    print(json.dumps(main(), indent=2, sort_keys=True))
