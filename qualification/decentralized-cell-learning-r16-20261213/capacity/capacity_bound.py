"""Exact in-sample bounds for one fixed predictor of binary X; no training."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
import platform
import random
import numpy as np

EXPECTED_SHA = "118f91e31b0894d399bb940bc143cd0b8e9732f077c7219d9fbc525bfebf5bb9"


def number(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator), "decimal": float(value)}


def bounds(x, labels, owners):
    if (x.ndim != 2 or x.dtype.kind not in "iu" or len(x) == 0
            or labels.shape != (len(x),) or owners.shape != (len(x),)
            or labels.dtype.kind not in "iu" or owners.dtype.kind not in "iu"
            or not np.all((x == 0) | (x == 1))):
        raise ValueError("nonempty aligned binary rows and integer labels/owners required")
    groups, joint = defaultdict(Counter), defaultdict(Counter)
    owner_counts = Counter(map(int, owners))
    for row, label, owner in zip(x.astype(np.uint8), labels, owners):
        key, y, o = row.tobytes(), int(label), int(owner)
        groups[key][y] += 1
        joint[key, o][y] += 1
    n, owner_total = len(x), len(owner_counts)
    weighted = defaultdict(lambda: defaultdict(Fraction))
    for (key, owner), counts in joint.items():
        for label, count in counts.items():
            weighted[key][label] += Fraction(count, owner_counts[owner])

    def summary(table, owner_equal):
        best = sum(max(counts.values()) for counts in table.values())
        conflicts = [counts for counts in table.values() if len(counts) > 1]
        return {"distinct_groups": len(table), "conflicting_groups": len(conflicts),
                "rows_in_conflicting_groups": sum(sum(c.values()) for c in conflicts),
                "maximum_correct_rows": best, "unavoidable_row_errors": n - best,
                "row_weighted_bound": number(Fraction(best, n)),
                "owner_equal_weight_bound": number(owner_equal)}

    shared_owner_bound = sum((max(c.values()) for c in weighted.values()), Fraction()) / owner_total
    conditional_owner_bound = sum((Fraction(max(c.values()), owner_counts[o])
                                   for (_, o), c in joint.items()), Fraction()) / owner_total
    result = {"rows": n, "input_bits": x.shape[1], "owners": owner_total,
              "x_only": summary(groups, shared_owner_bound),
              "x_owner_conditioned": summary(joint, conditional_owner_bound)}
    assert result["x_owner_conditioned"]["maximum_correct_rows"] >= result["x_only"]["maximum_correct_rows"]
    assert conditional_owner_bound >= shared_owner_bound
    return result


def brute_force(rows, labels, owners, conditional):
    """Enumerate predictors directly without using the aggregate formula."""
    keys = [(tuple(map(int, row)), int(o)) if conditional else tuple(map(int, row))
            for row, o in zip(rows, owners)]
    unique_keys, classes = sorted(set(keys)), sorted(set(map(int, labels)))
    owner_ids = sorted(set(map(int, owners)))
    best_rows, best_owners, enumerated = Fraction(-1), Fraction(-1), 0
    for assignments in product(classes, repeat=len(unique_keys)):
        mapping = dict(zip(unique_keys, assignments))
        correct = [mapping[key] == int(label) for key, label in zip(keys, labels)]
        row_score = Fraction(sum(correct), len(rows))
        owner_score = sum((Fraction(sum(ok for ok, o in zip(correct, owners) if o == owner),
                                   sum(o == owner for o in owners)) for owner in owner_ids), Fraction()) / len(owner_ids)
        best_rows, best_owners = max(best_rows, row_score), max(best_owners, owner_score)
        enumerated += 1
    return number(best_rows), number(best_owners), enumerated


def verify_small_examples():
    rng = random.Random(16131)
    cases = [(np.zeros((11, 1), dtype=np.uint8), np.array([0] * 9 + [1, 1]), np.array([0] * 9 + [1, 2]))]
    for _ in range(12):
        cases.append((np.array([[rng.randrange(2)] for _ in range(8)], dtype=np.uint8),
                      np.array([rng.randrange(3) for _ in range(8)]), np.array([0, 1] * 4)))
    enumerated = 0
    for rows, labels, owners in cases:
        report = bounds(rows, labels, owners)
        for conditional, key in [(False, "x_only"), (True, "x_owner_conditioned")]:
            row_score, owner_score, count = brute_force(rows, labels, owners, conditional)
            assert report[key]["row_weighted_bound"] == row_score
            assert report[key]["owner_equal_weight_bound"] == owner_score
            enumerated += count
        order = np.arange(len(rows))[::-1]
        assert report == bounds(rows[order], labels[order], owners[order])
        repeated = bounds(np.repeat(rows, 2, axis=0), np.repeat(labels, 2), np.repeat(owners, 2))
        for key in ["x_only", "x_owner_conditioned"]:
            for score in ["row_weighted_bound", "owner_equal_weight_bound"]:
                assert report[key][score] == repeated[key][score]
            assert repeated[key]["unavoidable_row_errors"] == 2 * report[key]["unavoidable_row_errors"]
    example = bounds(*cases[0])
    assert example["x_only"]["row_weighted_bound"] == number(Fraction(9, 11))
    assert example["x_only"]["owner_equal_weight_bound"] == number(Fraction(2, 3))
    assert example["x_owner_conditioned"]["row_weighted_bound"] == number(Fraction(1))
    return {"examples": len(cases), "predictors_enumerated": enumerated,
            "row_and_owner_objectives_can_choose_different_labels": True,
            "permutation_invariance": True, "uniform_replication_invariance": True,
            "conditional_bound_monotonicity": True, "mismatches": 0}


def main():
    if not __debug__:
        raise RuntimeError("run without -O: verification uses assertions")
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("results.json"))
    args = parser.parse_args()
    checks = verify_small_examples()
    if hashlib.sha256(args.input.read_bytes()).hexdigest() != EXPECTED_SHA:
        raise ValueError("dataset digest mismatch")
    with np.load(args.input, allow_pickle=False) as data:
        x, z = data["X"], data["Z"]
        if x.shape != (15607, 61) or x.dtype != np.uint8 or z.ndim != 2 or z.shape[0] != len(x) or z.shape[1] < 2:
            raise ValueError("unexpected pinned data shape")
        labels, owners = z[:, 0], z[:, 1]
        if sorted(np.unique(labels).tolist()) != list(range(27)) or len(np.unique(owners)) != 87:
            raise ValueError("unexpected labels or owner count")
        result = bounds(x, labels, owners)
    result["verification"] = checks
    result["provenance"] = {"dataset_sha256": EXPECTED_SHA,
                            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                            "protocol_sha256": hashlib.sha256(Path(__file__).with_name("PROTOCOL.md").read_bytes()).hexdigest(),
                            "python": platform.python_version(), "numpy": np.__version__,
                            "scope": "fixed in-sample predictor; exposed labels; no new model performance evidence"}
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
