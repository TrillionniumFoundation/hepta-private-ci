"""Frozen-law cost-only NDU: exact interval DP, distributions, native fixtures."""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
import gzip
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import time

S = 1 << 32
LABELS = ("original", "belief_only", "q_only", "combined")
ZERO = (F(0), F(0))
ONE = (F(1), F(1))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unpack(word):
    raw = bytes.fromhex(word)
    assert len(raw) in (8, 16, 48)
    values = struct.unpack("<" + "d" * (len(raw) // 8), raw)
    assert all(math.isfinite(v) for v in values)
    return tuple(F(v) for v in values)


def probability(word):
    lo, hi = unpack(word)
    assert lo <= hi
    result = (max(F(0), lo), min(F(1), hi))
    assert result[0] <= result[1]
    return result


def q32(word):
    value, = unpack(word)
    assert 0 <= value <= 1
    scaled = value * S
    q, r = divmod(scaled.numerator, scaled.denominator)
    q += int(2 * r > scaled.denominator or
             (2 * r == scaled.denominator and q % 2 == 1))
    assert 0 <= q <= S
    return q


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def subtract(a, b):
    return (a[0] - b[1], a[1] - b[0])


def intersect(a, b):
    result = (max(a[0], b[0]), min(a[1], b[1]))
    assert result[0] <= result[1], (a, b)
    return result


def positive_product(a, b):
    assert min(a + b) >= 0
    return (a[0] * b[0], a[1] * b[1])


def affine(p, intercept, slope):
    values = (intercept + slope * p[0], intercept + slope * p[1])
    return min(values), max(values)


def expectation(masses, values):
    assert len(masses) == len(values) and masses
    assert all(0 <= a <= b <= 1 for a, b in masses)
    lower_mass = sum((p[0] for p in masses), F(0))
    upper_mass = sum((p[1] for p in masses), F(0))
    assert lower_mass <= 1 <= upper_mass, (lower_mass, upper_mass)
    results = []
    for endpoint, reverse in ((0, False), (1, True)):
        total = sum((p[0] * v[endpoint] for p, v in zip(masses, values)), F(0))
        remaining = 1 - lower_mass
        order = sorted(range(len(values)), key=lambda i: (values[i][endpoint], i), reverse=reverse)
        for i in order:
            moved = min(remaining, masses[i][1] - masses[i][0])
            total += moved * values[i][endpoint]
            remaining -= moved
        assert remaining == 0
        results.append(total)
    assert results[0] <= results[1]
    return tuple(results)


def display(interval):
    return {"lo": str(interval[0]), "hi": str(interval[1]),
            "display": [float(interval[0]), float(interval[1])]}


def signs(rows):
    result = {"strict_positive": 0, "exact_zero": 0, "strict_negative": 0,
              "nonnegative": 0, "indeterminate": 0}
    for interval in rows:
        result["nonnegative"] += interval[0] >= 0
        if interval[0] > 0:
            result["strict_positive"] += 1
        elif interval == ZERO:
            result["exact_zero"] += 1
        elif interval[1] < 0:
            result["strict_negative"] += 1
        else:
            result["indeterminate"] += 1
    result["all_nonnegative"] = result["nonnegative"] == len(rows)
    result["total"] = len(rows)
    return result


class World:
    def __init__(self, index, responses, path_cap, domain_cap):
        self.index = index
        self.rows = responses["original"]["worlds"][index]["rows"]
        self.n = len(self.rows)
        self.path_cap = path_cap
        self.actions = {}
        self.edges = []
        self.posterior = []
        self.conversion_errors = []
        self.public_sha = responses["original"]["worlds"][index]["public_sha256"]
        for label in LABELS:
            world = responses[label]["worlds"][index]
            assert world["public_sha256"] == self.public_sha and len(world["rows"]) == self.n
            chosen = []
            for i, (base, row) in enumerate(zip(self.rows, world["rows"])):
                assert row["native_state_index"] == i
                for field in ("state", "state_key_hex", "state_sha256", "legal", "branches",
                              "verifier_endpoint_f64_le_hex", "baseline_action", "baseline_scores_f64_le_hex"):
                    assert row[field] == base[field], (label, i, field)
                key = bytes.fromhex(row["state_key_hex"])
                assert sha(key) == row["state_sha256"] and json.loads(key) == row["state"]
                scores = unpack(row["candidate_scores_f64_le_hex"])
                action = max((a for a in range(6) if row["legal"][a]), key=lambda a: (scores[a], -a))
                assert action == row["candidate_action"]
                baseline = unpack(row["baseline_scores_f64_le_hex"])
                assert max((a for a in range(6) if row["legal"][a]), key=lambda a: (baseline[a], -a)) == row["baseline_action"]
                chosen.append(action)
            self.actions[label] = tuple(chosen)
        assert self.n == (442, 350)[index]
        assert self.rows[0]["state"]["tick"] == 0
        for i, row in enumerate(self.rows):
            groups = defaultdict(list)
            self.posterior.append(probability(row["verifier_endpoint_f64_le_hex"]))
            for b in row["branches"]:
                a = b["action"]
                j = b["next_native_state_index"]
                assert a in (1, 2, 3) and row["legal"][a] and 0 <= j < self.n
                assert self.rows[j]["state"]["tick"] > row["state"]["tick"]
                fee_word = b["fee_f64_le_hex"]
                fee, = unpack(fee_word)
                represented_difference = float(F(self.rows[j]["state"]["charges"]) - F(row["state"]["charges"]))
                assert struct.pack("<d", represented_difference).hex() == fee_word
                cost = q32(fee_word)
                self.conversion_errors.append(abs(F(cost, S) - fee))
                p = probability(b["normalized_probability_f64_le_hex"])
                groups[a].append((j, cost, p, fee_word))
            for a in (1, 2, 3):
                assert bool(groups[a]) == row["legal"][a]
                if groups[a]:
                    expectation([x[2] for x in groups[a]], [ZERO] * len(groups[a]))
            self.edges.append(dict(groups))
        assert max(r["state"]["tick"] for r in self.rows) <= 6
        domain = {(i, 0) for i in range(self.n)}
        pending = list(domain)
        for i, cost in pending:
            for branches in self.edges[i].values():
                for j, fee, _, _ in branches:
                    next_state = (j, cost + fee)
                    assert next_state[1] <= 6 * S
                    if next_state not in domain:
                        domain.add(next_state)
                        pending.append(next_state)
                        assert len(domain) <= domain_cap
        self.domain = tuple(sorted(domain))

    def terminal_coefficients(self, action, cost):
        if action == 0:
            return F(max(-S, -cost), S), F(0)
        low, high = F(-1), F(max(-S, S - cost), S)
        assert action in (4, 5)
        return (low, high - low) if action == 5 else (high, low - high)

    def terminal(self, i, action, cost):
        return affine(self.posterior[i], *self.terminal_coefficients(action, cost))

    @lru_cache(None)
    def signatures(self, i):
        row = self.rows[i]
        found = {((), terminal) for a in (0, 4, 5) if row["legal"][a]
                 for terminal in ((0,) if a == 0 else (-S, S))}
        for branches in self.edges[i].values():
            for j, _, _, fee_word in branches:
                found.update(((fee_word,) + sequence, terminal)
                             for sequence, terminal in self.signatures(j))
        assert len(found) <= self.path_cap
        return frozenset(found)

    @lru_cache(None)
    def value(self, label, i, cost):
        if cost >= 2 * S:
            return F(-1), F(-1)
        action = self.actions[label][i]
        if action in (0, 4, 5):
            return self.terminal(i, action, cost)
        branches = self.edges[i][action]
        return expectation([x[2] for x in branches],
                           [self.value(label, j, cost + fee) for j, fee, _, _ in branches])

    @lru_cache(None)
    def optimal(self, i, cost):
        if cost >= 2 * S:
            return F(-1), F(-1)
        choices = []
        for action in range(6):
            if not self.rows[i]["legal"][action]:
                continue
            if action in (0, 4, 5):
                choices.append(self.terminal(i, action, cost))
            else:
                branches = self.edges[i][action]
                choices.append(expectation([x[2] for x in branches],
                                           [self.optimal(j, cost + fee) for j, fee, _, _ in branches]))
        return max(x[0] for x in choices), max(x[1] for x in choices)

    @lru_cache(None)
    def delta(self, new, old, i, cost):
        an, ao = self.actions[new][i], self.actions[old][i]
        direct = subtract(self.value(new, i, cost), self.value(old, i, cost))
        if cost >= 2 * S:
            coupled = ZERO
        elif an in (0, 4, 5) and ao in (0, 4, 5):
            bn, sn = self.terminal_coefficients(an, cost)
            bo, so = self.terminal_coefficients(ao, cost)
            coupled = affine(self.posterior[i], bn - bo, sn - so)
        elif an == ao:
            branches = self.edges[i][an]
            coupled = expectation([x[2] for x in branches],
                                  [self.delta(new, old, j, cost + fee) for j, fee, _, _ in branches])
        else:
            coupled = direct
        return intersect(direct, coupled)

    @lru_cache(None)
    def distribution(self, label, i):
        action = self.actions[label][i]
        if action == 0:
            return ((0, ONE),)
        if action in (4, 5):
            p = self.posterior[i]
            complement = (1 - p[1], 1 - p[0])
            win = p if action == 5 else complement
            lose = complement if action == 5 else p
            return ((-S, lose), (S, win))
        atoms = defaultdict(lambda: ZERO)
        for j, fee, mass, _ in self.edges[i][action]:
            for utility, conditional in self.distribution(label, j):
                atom = max(-S, utility - fee)
                atoms[atom] = add(atoms[atom], positive_product(mass, conditional))
        bounded = tuple((u, intersect(p, (F(0), F(1)))) for u, p in sorted(atoms.items()))
        expectation([p for _, p in bounded], [(F(u, S), F(u, S)) for u, _ in bounded])
        return bounded

    def report(self, signature_ids):
        details = {"native_state_rows": [], "augmented_rows": [], "all_path_signature_ids_by_state": []}
        summaries = {}
        distribution_checks = 0
        for label in LABELS:
            largest_atoms = 0
            for i in range(self.n):
                atoms = self.distribution(label, i)
                distribution_checks += 1
                largest_atoms = max(largest_atoms, len(atoms))
                distribution_value = expectation([p for _, p in atoms],
                                                 [(F(u, S), F(u, S)) for u, _ in atoms])
                value = intersect(distribution_value, self.value(label, i, 0))
                details["native_state_rows"].append({"policy": label, "state": i,
                    "state_sha256": self.rows[i]["state_sha256"], "value": display(value),
                    "augmented_value": display(self.value(label, i, 0)),
                    "distribution_value": display(distribution_value),
                    "utility_atoms": [[u, str(p[0]), str(p[1])] for u, p in atoms]})
            root = self.value(label, 0, 0)
            gap = intersect(subtract(self.optimal(0, 0), root), (F(0), F(2)))
            summaries[label] = {"root_value": display(root), "root_oracle_gap": display(gap),
                                "largest_utility_distribution_atoms": largest_atoms}
        comparisons = [(new, old) for old in ("original", "belief_only") for new in LABELS if new != old]
        for new, old in comparisons:
            zero_cost = [self.delta(new, old, i, 0) for i in range(self.n)]
            augmented = [self.delta(new, old, i, c) for i, c in self.domain]
            summaries[new].setdefault("comparisons", {})[old] = {
                "root_delta": display(self.delta(new, old, 0, 0)),
                "state_cost_zero": signs(zero_cost), "all_augmented_states": signs(augmented)}
        for i, cost in self.domain:
            details["augmented_rows"].append({"state": i, "cumulative_cost_raw": cost,
                "values": {label: display(self.value(label, i, cost)) for label in LABELS},
                "optimal": display(self.optimal(i, cost)),
                "deltas": {new + "-" + old: display(self.delta(new, old, i, cost)) for new, old in comparisons}})
        for i in range(self.n):
            details["all_path_signature_ids_by_state"].append({"state": i,
                "signature_ids": sorted(signature_ids[x] for x in self.signatures(i))})
        summary = {"public_sha256": self.public_sha, "native_states": self.n,
                   "augmented_states": len(self.domain), "distribution_crosschecks": distribution_checks,
                   "oracle_root_value": display(self.optimal(0, 0)), "policies": summaries,
                   "max_individual_fee_conversion_error": str(max(self.conversion_errors)),
                   "global_six_edge_conversion_bound": str(F(6, 2 * S)),
                   "all_legal_path_signatures": len(set().union(*(self.signatures(i) for i in range(self.n)))),
                   "maximum_path_events": max(len(x[0]) for i in range(self.n) for x in self.signatures(i))}
        return summary, details


def main():
    root = Path(sys.argv[1]).resolve()
    raw_plan = (root / "PLAN.json").read_bytes()
    assert sha(raw_plan) == sys.argv[2]
    plan = json.loads(raw_plan)
    for name, pin in plan["sources"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
    for name, pin in plan["inputs"].items():
        raw = (root / name).read_bytes()
        assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], name
    output = root / "output"
    output.mkdir(exist_ok=False)
    started = time.perf_counter()
    responses = {label: json.loads(gzip.decompress((root / "inputs" / (label + ".response.json.gz")).read_bytes()))
                 for label in LABELS}
    base = responses["original"]
    assert base["original_sha256"] == base["candidate_sha256"]
    parent = json.loads((root / "inputs/PARENT_ABLATION_PLAN.json").read_bytes())
    assert base["source_identity"] == parent["reader_source_identity"]
    assert base["original_sha256"] == parent["inputs"]["original"]["sha256"]
    assert responses["belief_only"]["candidate_sha256"] == parent["inputs"]["belief"]["sha256"]
    assert responses["combined"]["candidate_sha256"] == parent["inputs"]["combined"]["sha256"]
    for i, world in enumerate(base["worlds"]):
        assert world["public_sha256"] == parent["inputs"]["public_" + ("0000", "0032")[i]]["sha256"]
    for value in responses.values():
        assert value["original_sha256"] == base["original_sha256"]
        assert value["source_identity"] == base["source_identity"]
        assert len(value["worlds"]) == 2
        assert value["external_hidden_scores_or_graphs_accepted"] is False
    worlds = [World(i, responses, plan["limits"]["path_signatures"], plan["limits"]["augmented_states"])
              for i in range(2)]
    all_signatures = sorted(set().union(*(w.signatures(i) for w in worlds for i in range(w.n))))
    assert len(all_signatures) <= plan["limits"]["path_signatures"]
    signature_ids = {}
    fixtures = []
    for sequence, terminal in all_signatures:
        identifier = sha(encode([list(sequence), terminal]))
        signature_ids[(sequence, terminal)] = identifier
        fixtures.append({"id": identifier, "fees_f64_le_hex": list(sequence), "terminal_raw": terminal})
    native_fixture = {"schema": "hepta.ndu-cost-only-native-fixtures.v1", "plan_sha256": sha(raw_plan), "paths": fixtures}
    raw = encode(native_fixture)
    assert len(raw) <= plan["limits"]["native_fixture_bytes"]
    (output / "NATIVE_FIXTURES.json").write_bytes(raw)
    result = {"schema": "hepta.ndu-cost-only-interval-evaluation.v1", "plan_sha256": sha(raw_plan),
              "native_fixture_sha256": sha(raw), "native_fixture_bytes": len(raw),
              "distinct_native_path_signatures": len(fixtures), "worlds": [],
              "original_native_linear_verdicts": {label: responses[label]["cohort_quality"] for label in LABELS},
              "model_calls": 0, "training_steps": 0, "native_path_calls_yet": 0,
              "research_objective_only": True, "production_admission": False,
              "market_law_authenticated": False, "probability_midpoints_used": False,
              "probability_enclosures_rederived_from_physical_encoder": False,
              "unrestricted_augmented_reference_is_weight_reachable": False}
    for i, world in enumerate(worlds):
        summary, details = world.report(signature_ids)
        raw_detail = encode(details)
        compressed = gzip.compress(raw_detail, mtime=0)
        (output / f"WORLD_{i}_DETAILS.json.gz").write_bytes(compressed)
        summary["details"] = {"uncompressed_bytes": len(raw_detail), "uncompressed_sha256": sha(raw_detail),
                              "gzip_bytes": len(compressed), "gzip_sha256": sha(compressed)}
        result["worlds"].append(summary)
    result["mean_root_values"] = {label: display(tuple(sum((w.value(label, 0, 0)[e] for w in worlds), F(0)) / 2
                                                        for e in (0, 1))) for label in LABELS}
    result["mean_root_deltas_vs_original"] = {label: display(tuple(sum((w.delta(label, "original", 0, 0)[e] for w in worlds), F(0)) / 2
                                                                    for e in (0, 1))) for label in LABELS}
    result["evaluation_wall_seconds"] = time.perf_counter() - started
    assert result["evaluation_wall_seconds"] < plan["limits"]["evaluation_seconds"]
    for name, pin in plan["sources"].items():
        assert sha((root / name).read_bytes()) == pin["sha256"]
    for name, pin in plan["inputs"].items():
        assert sha((root / name).read_bytes()) == pin["sha256"]
    (output / "PYTHON_RESULT.json").write_bytes(encode(result))
    print(json.dumps({"result_sha256": sha((output / "PYTHON_RESULT.json").read_bytes()),
                      "path_signatures": len(fixtures), "augmented_states": [len(w.domain) for w in worlds],
                      "wall_seconds": result["evaluation_wall_seconds"],
                      "mean_root_values": result["mean_root_values"],
                      "mean_root_deltas_vs_original": result["mean_root_deltas_vs_original"]}, indent=2))


if __name__ == "__main__":
    main()
