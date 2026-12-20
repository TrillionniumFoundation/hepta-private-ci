"""Frozen finite arithmetic/source check; no model forward or training."""

import argparse
import ast
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import re
import sys
import time
from fractions import Fraction as F
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parent
FULL_MENU = (0, 1, 2, 3, 4)
GRID = (1, 2, 3, 4, 8, 16, 21)
WALL_LIMIT_SECONDS = 60


def need(condition, message):
    if not condition:
        raise ValueError(message)


def fraction_pair(value):
    return [str(value.numerator), str(value.denominator)]


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


class ExactIntegerWords:
    """The source allocator only needs detach().tolist(); this is not Torch."""

    def __init__(self, values):
        self.values = [float(v) for v in values]
        need(all(F.from_float(v) == original for v, original in zip(self.values, values)),
             "synthetic integers must survive the represented float conversion")

    def detach(self):
        return self

    def tolist(self):
        return list(self.values)


def load_source_allocator():
    mapping = json.loads((ROOT / "SOURCE_MAP.json").read_text(encoding="utf-8"))
    source_text = None
    for row in mapping["sources"]:
        if "snapshot" not in row:
            continue
        raw = (ROOT / row["snapshot"]).read_bytes()
        need(sha256(raw) == row["sha256"], "snapshot SHA256: " + row["snapshot"])
        if row["snapshot_kind"] == "complete_blob":
            git_identity = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            need(git_identity == row["git_blob"], "complete source Git blob identity")
        if row["role"] == "actual_allocator_and_memory_tree":
            source_text = raw.decode("utf-8")
    need(source_text is not None, "complete pinned allocator source")
    parsed = ast.parse(source_text)
    functions = [node for node in parsed.body
                 if isinstance(node, ast.FunctionDef) and node.name == "integer_policy"]
    need(len(functions) == 1 and not functions[0].decorator_list, "one undecorated allocator")
    isolated = ast.Module(body=functions, type_ignores=[])
    namespace = {"F": F, "codec": SimpleNamespace(need=need), "pair": fraction_pair}
    exec(compile(isolated, "pinned_integer_policy_only", "exec"), namespace)
    return namespace["integer_policy"], mapping


def independent_rule(weights, legal=FULL_MENU):
    """Select a bonus subset by exact objective, independently of source sorting."""
    need(len(weights) == 5 and all(v > 0 for v in weights), "five positive synthetic weights")
    need(legal and tuple(sorted(set(legal))) == legal, "ordered nonempty menu")
    total = sum((F(weights[j]) for j in legal), F(0))
    normalized = [F(weights[j]) / total if j in legal else F(0) for j in range(5)]
    quota = [F(16 - len(legal)) * p for p in normalized]
    whole = [int(q) for q in quota]
    residual = [q - n for q, n in zip(quota, whole)]
    size = 16 - len(legal) - sum(whole)
    bonus = min(itertools.combinations(legal, size),
                key=lambda subset: (-sum((residual[j] for j in subset), F(0)), subset))
    counts = [whole[j] + int(j in legal) + int(j in bonus) for j in range(5)]
    return counts, [fraction_pair(p) for p in normalized]


def check_case(source_rule, weights, legal=FULL_MENU):
    reference = independent_rule(weights, legal)
    actual = source_rule(ExactIntegerWords(weights), legal)
    need(actual == reference, "source/reference allocator disagreement: " + str(weights))
    need(sum(actual[0]) == 16, "mass 16")
    return actual[0]


def boundary_checks(source_rule):
    examples = (
        ("uniform_tie", (1, 1, 1, 1, 1), FULL_MENU, (4, 3, 3, 3, 3)),
        ("ideal_cap_witness", (16, 1, 1, 1, 1), FULL_MENU, (10, 2, 2, 1, 1)),
        ("ratio_21_boundary", (42, 7, 2, 2, 2), FULL_MENU, (10, 3, 1, 1, 1)),
        ("ratio_below_21", (419, 70, 20, 20, 20), FULL_MENU, (9, 3, 2, 1, 1)),
        ("ratio_20_example", (40, 7, 2, 2, 2), FULL_MENU, (9, 3, 2, 1, 1)),
        ("outside_ratio_count_11", (47, 2, 2, 2, 2), FULL_MENU, (11, 2, 1, 1, 1)),
        ("outside_ratio_count_12", (1000, 1, 1, 1, 1), FULL_MENU, (12, 1, 1, 1, 1)),
        ("singleton_menu", (1, 1, 1, 1, 1), (0,), (16, 0, 0, 0, 0)),
        ("two_action_menu", (16, 1, 1, 1, 1), (0, 4), (14, 0, 0, 0, 2)),
    )
    records = []
    for name, weights, legal, expected in examples:
        counts = check_case(source_rule, weights, legal)
        need(tuple(counts) == expected, "predeclared boundary: " + name)
        records.append({"name": name, "weights": list(weights), "legal": list(legal),
                        "counts": counts, "ratio": fraction_pair(F(max(weights), min(weights)))})
    return records


def synthetic_grid(source_rule, tick):
    digest, maximum, rows = hashlib.sha256(), 0, 0
    histogram = {}
    for weights in itertools.product(GRID, repeat=5):
        counts = check_case(source_rule, weights)
        need(max(weights) <= 21 * min(weights), "grid within the ratio hypothesis")
        need(1 <= min(counts) and max(counts) <= 10, "count bound on fixed grid")
        maximum = max(maximum, max(counts))
        key = ",".join(map(str, counts))
        histogram[key] = histogram.get(key, 0) + 1
        digest.update((",".join(map(str, weights)) + ":" + key + "\n").encode("ascii"))
        rows += 1
        if rows % 256 == 0:
            tick()
    need(rows == 16807, "complete ordered fixed grid")
    return {"cases": rows, "observed_max_count": maximum,
            "ordered_results_sha256": digest.hexdigest(), "count_histogram": histogram}


def full_leaf_expansion(root, children):
    """Direct 73-leaf path count, text-support update, and depth fee."""
    support = [64 * root[4], 0, 0]
    count_sum, fee_numerator, leaves, last_min = 64 * root[4], 640 * root[4], 1, 1024
    for action in range(4):
        for sign in range(2):
            second = children[action][sign]
            first_text = sign + 1 if action == 0 else 0
            count = 2 * root[action] * second[4]
            support[first_text] += count
            count_sum += count
            fee_numerator += 15 * count
            leaves += 1
            for next_action in range(4):
                for next_sign in range(2):
                    count = root[action] * second[next_action]
                    final_text = next_sign + 1 if next_action == 0 else first_text
                    support[final_text] += count
                    count_sum += count
                    fee_numerator += 19 * count
                    leaves += 1
                    last_min = min(last_min, count)
    need(count_sum == 1024 and sum(support) == 1024 and leaves == 73, "whole H2 leaf measure")
    return support, F(fee_numerator, 1024 * 64), last_min


def grouped_support(root, children):
    x = [[child[0] for child in pair] for pair in children]
    initial = 64 * root[4] + sum(2 * root[a] * (16 - x[a][s])
                                for a in range(1, 4) for s in range(2))
    final = sum(root[a] * x[a][s] for a in range(4) for s in range(2))
    return [initial] + [2 * root[0] * (16 - x[0][s]) + final for s in range(2)]


def finite_tree_checks(tick):
    low, high = (1, 10, 2, 2, 1), (10, 2, 2, 1, 1)
    patterns = (
        ((low, low), (high, high), (high, high), (high, high)),
        ((high, low), (low, low), (low, low), (low, low)),
        ((low, high), (low, low), (low, low), (low, low)),
    )
    stop_children = tuple(((2, 2, 1, 1, 10), (2, 2, 1, 1, 10)) for _ in range(4))
    minima, retained_min, last_min = [1024, 1024, 1024], 1024, 1024
    minimum_fee, root_cases, expansion_cases = F(1), 0, 0
    for first in itertools.product(range(1, 11), repeat=4):
        stop = 16 - sum(first)
        if not 1 <= stop <= 10:
            continue
        root = first + (stop,)
        root_cases += 1
        for children in patterns:
            support, _fee, last = full_leaf_expansion(root, children)
            need(support == grouped_support(root, children), "independent support grouping")
            need(support[0] >= 184 and min(support[1:]) >= 33, "support lower bounds")
            minima = [min(old, new) for old, new in zip(minima, support)]
            retained_min = min(retained_min, *(2 * root[0] * (16 - children[0][s][0])
                                               for s in range(2)))
            last_min = min(last_min, last)
            expansion_cases += 1
        _support, fee, _last = full_leaf_expansion(root, stop_children)
        need(fee >= F(199, 1024), "fee lower bound with all continuation STOP counts 10")
        minimum_fee = min(minimum_fee, fee)
        expansion_cases += 1
        if root_cases % 128 == 0:
            tick()
    need(root_cases == 1340 and expansion_cases == 5360, "complete finite root domain")
    need(minima == [184, 33, 33] and retained_min == 12 and last_min == 1,
         "sharp constants in the declared larger nodewise-count class")
    need(minimum_fee == F(199, 1024), "declared nodewise fee minimum")
    return {"root_count_tables": root_cases, "synthetic_complete_trees": expansion_cases,
            "support_minima_numerator_over_1024": minima,
            "first_payload_retained_minimum_numerator_over_1024": retained_min,
            "last_payload_minimum_numerator_over_1024": last_min,
            "minimum_expected_fee": fraction_pair(minimum_fee),
            "ce_upper_bound": fraction_pair(1 - minimum_fee),
            "shared_actor_realizability_of_enumerated_trees": "not_asserted"}


def rational_certificates(source_rule):
    need(F(231, 25) - 9 == F(6, 25) < F(3, 7), "strict remainder separation")
    need(F(1331, 64) < 21, "rational upper bound on e cubed")
    need(sum((F(7, 5) ** n / math.factorial(n) for n in range(6)), F(0)) > 4,
         "finite-series log4 witness")
    need(F(5, 2) ** 4 > 29, "finite lower bound for tanh2 witness")
    need(F(184, 1024 * 63) == F(23, 8064), "wrong initial text gap")
    need(F(33, 1024 * 63) == F(11, 21504), "wrong signed text gap")
    need(F(10, 64) + F(5, 64) * F(3, 8) + F(4, 64) * F(9, 64) == F(199, 1024),
         "expected fee identity")
    features = (0,) * 16 + (1, 0) + (1,) * 4 + (1,)
    first = check_case(source_rule, (16, 1, 1, 1, 1))
    second = check_case(source_rule, (1, 16, 1, 1, 1))
    need(len(features) == 23 and first != second, "two different requested policies at identical features")
    return {"identical_augmented_feature_rows": [list(features), list(features)],
            "individually_realizable_ideal_count_targets": [first, second],
            "simultaneous_deterministic_realization": False,
            "synthetic_example_only": True}


def file_identities():
    names = ("check_actor_realizability.py", "PROTOCOL_ZH.md", "THEOREM_ZH.md", "SOURCE_MAP.json",
             "source_tree_ae8ae423.py.txt", "source_policy_281650ab.py.txt")
    return {name: sha256((ROOT / name).read_bytes()) for name in names}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    need(re.fullmatch("[0-9a-f]{40}", args.frozen_commit) is not None, "actual frozen commit format")
    need(not args.output.exists(), "output already exists; historical results must not be replaced")
    started, cpu_started = time.monotonic(), time.process_time()
    report = {"schema": "hepta-actor-realizability-check.v1", "declared_frozen_commit": args.frozen_commit,
              "frozen_commit_locally_verified": False, "phase": "synthetic_arithmetic_and_source_only",
              "python": platform.python_version(), "platform": platform.platform(),
              "model_forward_calls": 0, "training_steps": 0, "actual_current_node_records_audited": 0,
              "checkpoint_modified": False}

    def tick():
        need(time.monotonic() - started <= WALL_LIMIT_SECONDS, "fixed cooperative wall budget exhausted")

    try:
        report["source_file_sha256"] = file_identities()
        allocator, mapping = load_source_allocator()
        report["reviewed_research_head"] = mapping["reviewed_research_head"]
        report["boundaries"] = boundary_checks(allocator)
        report["synthetic_grid"] = synthetic_grid(allocator, tick)
        report["synthetic_tree_checks"] = finite_tree_checks(tick)
        report["shared_feature_counterexample"] = rational_certificates(allocator)
        tick()
        report["status"] = "PASS"
    except Exception as error:
        report["status"] = "FAIL"
        report["error"] = {"type": type(error).__name__, "message": str(error)}
    report["wall_seconds"] = time.monotonic() - started
    report["cpu_seconds"] = time.process_time() - cpu_started
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(report, output, ensure_ascii=False, indent=2, sort_keys=True)
        output.write("\n")
    print(json.dumps({"status": report["status"], "output": str(args.output),
                      "wall_seconds": report["wall_seconds"]}, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
