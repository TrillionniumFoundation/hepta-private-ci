"""Small independent integer-envelope and threshold checks; no dataset replay."""

import argparse
import hashlib
import json
from math import isqrt
from pathlib import Path


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fast-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = Path(__file__).with_name("SOURCE_MANIFEST.json")
    pinned = json.loads(manifest.read_bytes())["files"]["r17_fast/fast_guard.py"]["sha256"]
    require(hashlib.sha256(args.fast_source.read_bytes()).hexdigest() == pinned, "fast source changed")
    limit, denominator = 2**63 - 1, 2**24
    width, rows, ridge, qmax = 128, 1_000_000, 1_000_000, 8 * denominator
    gq = width * (rows + ridge) * qmax
    dt = rows * denominator
    residual = gq + dt
    envelopes = {"gram_times_q": gq, "denominator_times_rhs": dt,
                 "residual": residual, "residual_column_difference": 2 * residual,
                 "score": width * qmax, "score_gap": 2 * width * qmax}
    require(all(0 <= value <= limit for value in envelopes.values()), "unsafe pre-square integer bound")
    checks = 0
    ceilings = list(range(513)) + [2**53 - 1, 2**53, 2**53 + 1,
                                  3037000499**2 - 1, 3037000499**2, limit]
    for ceiling in ceilings:
        for penalty in list(range(1, 33)) + [1_000_000]:
            threshold = isqrt(ceiling) // penalty
            gaps = {1, max(1, threshold - 1), max(1, threshold), threshold + 1, threshold + 2}
            for gap in gaps:
                for actual in {0, ceiling // 2, ceiling}:
                    if gap > threshold:
                        optimized = True
                    else:
                        scaled = gap * penalty
                        require(scaled * scaled <= limit, "small-gap square could overflow")
                        optimized = scaled * scaled > actual
                    require(optimized == ((gap * penalty) ** 2 > actual), "threshold predicate differs")
                    checks += 1
    # Exact zero-gap certification is first-index tie preservation only.
    ties = 0
    for winner in range(4):
        for other in range(4):
            if winner == other:
                continue
            for bound in (0, 1):
                accepted = bound == 0 and winner < other
                require(accepted == (not bound and min(winner, other) == winner), "tie rule")
                ties += 1
    result = {"passed": True, "fast_source_sha256": pinned,
              "source_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
              "inherited_profile_pre_square_bounds": envelopes,
              "threshold_cases": checks, "tie_cases": ties,
              "scope": "Finite arithmetic boundary checks plus separately written proof; no engine timing or new model evaluation."}
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
