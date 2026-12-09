"""Exact finite-history harmonic control with a complete joint-law frontier.

This is a finite rational policy-grid solver. It does not replace a neural
transition kernel with an empirical sample, infer hidden states, or optimize
shared neural parameters. Information revelation is explicit in the tree.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product
import hashlib
import json
import math
import re


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rational(value):
    require(isinstance(value, str), "Rational fields must be strings")
    result = F(value)
    require(str(result) == value, "Noncanonical rational")
    return result


def digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def transform(z, income, beta):
    require(z > 0 and income >= 0 and beta > 0, "Nonpositive harmonic domain")
    return z / (income * z + beta)


@dataclass(frozen=True)
class Record:
    law: tuple
    cost: tuple
    inverse: F
    policy: tuple

    def key(self):
        return self.law, self.cost

    def serial(self):
        return {
            "law": list(map(str, self.law)),
            "cost": list(map(str, self.cost)),
            "inverse": str(self.inverse),
            "policy": dict(self.policy),
        }


class Model:
    def __init__(self, source):
        require(source["schema"] == "hepta.harmonic-law-grid.model.v1", "Wrong schema")
        self.source = source
        self.sha256 = digest(source)
        self.bindings = source["bindings"]
        require(
            set(self.bindings) == {"encoder", "target", "preference", "generation_kernel"}
            and all(re.fullmatch(r"[0-9a-f]{64}", x) for x in self.bindings.values()),
            "Four frozen source identities are required",
        )
        self.outputs = tuple(source["joint_outputs"])
        require(self.outputs and all(type(x) is str and x for x in self.outputs)
                and len(set(self.outputs)) == len(self.outputs), "Output labels")
        self.root = source["root"]
        raw_nodes = source["nodes"]
        require(len({row["id"] for row in raw_nodes}) == len(raw_nodes), "Duplicate history")
        self.nodes = {row["id"]: dict(row) for row in raw_nodes}
        require(self.root in self.nodes, "Absent root")
        self.order = sorted(self.nodes, key=lambda key: (self.nodes[key]["depth"], key))
        require(self.nodes[self.root]["depth"] == 0, "Root depth")
        self.resources = len(self.nodes[self.root]["budget"])
        require(self.resources > 0, "Empty budget vector")
        parents = {key: [] for key in self.nodes}
        for key in self.order:
            node = self.nodes[key]
            require(type(node["depth"]) is int and node["depth"] >= 0, "Invalid depth")
            node["budget"] = tuple(rational(x) for x in node["budget"])
            require(len(node["budget"]) == self.resources and min(node["budget"]) >= 0,
                    "Invalid pathwise budget")
            if "output" in node:
                require(type(node["output"]) is int and 0 <= node["output"] < len(self.outputs),
                        "Invalid complete output index")
                node["inverse"] = rational(node["inverse"])
                require(node["inverse"] > 0 and "actions" not in node, "Terminal domain")
                continue
            node["income"] = rational(node["income"])
            node["beta"] = rational(node["beta"])
            require(node["income"] >= 0 and node["beta"] > 0, "Harmonic parameters")
            actions = []
            for raw in node["actions"]:
                action = dict(raw)
                action["allocation"] = tuple(rational(x) for x in raw["allocation"])
                require(len(action["allocation"]) == 5 and min(action["allocation"]) >= 0
                        and sum(action["allocation"]) <= 1, "Allocation outside resource simplex")
                action["cost"] = tuple(rational(x) for x in raw["cost"])
                require(len(action["cost"]) == self.resources
                        and all(0 <= c <= b for c, b in zip(action["cost"], node["budget"], strict=True)),
                        "Action violates a pathwise budget")
                action["transitions"] = tuple((child, rational(p)) for child, p in raw["transitions"])
                require(action["transitions"] and all(p >= 0 for _, p in action["transitions"])
                        and sum(p for _, p in action["transitions"]) == 1, "Chance law")
                for child, probability in action["transitions"]:
                    require(child in self.nodes, "Missing complete history")
                    target = self.nodes[child]
                    require(target["depth"] == node["depth"] + 1, "Time order")
                    child_budget = tuple(F(x) for x in target["budget"])
                    require(child_budget == tuple(b - c for b, c in zip(node["budget"], action["cost"], strict=True)),
                            "Budget transition changed")
                    parents[child].append((key, action["name"]))
                actions.append(action)
            require(actions and len({a["name"] for a in actions}) == len(actions), "Actions")
            node["actions"] = tuple(actions)
            rows = tuple(tuple(rational(x) for x in row) for row in node["rows"])
            require(rows and len(set(rows)) == len(rows), "Duplicate or absent finite policy rows")
            require(all(len(row) == len(actions) and min(row) >= 0 and sum(row) == 1 for row in rows),
                    "Policy row is not a probability law")
            node["rows"] = rows
        require(not parents[self.root]
                and all(len(parents[key]) == 1 for key in self.nodes if key != self.root),
                "Use full histories: merged states require a separate sufficiency proof")
        self.decisions = tuple(key for key in self.order if "output" not in self.nodes[key])
        self.policy_count = math.prod(len(self.nodes[key]["rows"]) for key in self.decisions)

    def leaf(self, key):
        node = self.nodes[key]
        law = tuple(F(int(j == node["output"])) for j in range(len(self.outputs)))
        return Record(law, (F(0),) * self.resources, node["inverse"], ())

    def combine(self, key, row_index, selected):
        node = self.nodes[key]
        row = node["rows"][row_index]
        law = [F(0)] * len(self.outputs)
        cost = [F(0)] * self.resources
        z = F(0)
        policy = {key: row_index}
        for pa, action in zip(row, node["actions"], strict=True):
            if not pa:
                continue
            for coordinate, amount in enumerate(action["cost"]):
                cost[coordinate] += pa * amount
            for child, probability in action["transitions"]:
                mass = pa * probability
                if not mass:
                    continue
                record = selected[child]
                z += mass * record.inverse
                for coordinate, amount in enumerate(record.law):
                    law[coordinate] += mass * amount
                for coordinate, amount in enumerate(record.cost):
                    cost[coordinate] += mass * amount
                for history, choice in record.policy:
                    require(history not in policy, "A history was silently shared")
                    policy[history] = choice
        require(sum(law) == 1, "Lost terminal mass")
        return Record(tuple(law), tuple(cost), transform(z, node["income"], node["beta"]),
                      tuple(sorted(policy.items())))

    def complete_policy(self, record):
        result = dict(record.policy)
        for key in self.decisions:
            result.setdefault(key, 0)
        return result

    def evaluate(self, policy):
        require(set(policy) == set(self.decisions), "Incomplete policy, including zero-mass histories")
        records = {}
        for key in reversed(self.order):
            node = self.nodes[key]
            if "output" in node:
                records[key] = self.leaf(key)
            else:
                choice = policy[key]
                require(type(choice) is int and 0 <= choice < len(node["rows"]), "Unknown row")
                records[key] = self.combine(key, choice, records)
        return records[self.root]


def frontier(model):
    """For each exactly reachable (joint law, expected cost), keep minimal W."""
    tables = {}
    counts = {}
    for key in reversed(model.order):
        node = model.nodes[key]
        if "output" in node:
            leaf = model.leaf(key)
            tables[key] = {leaf.key(): leaf}
            counts[key] = {"combinations": 1, "retained": 1}
            continue
        retained = {}
        combinations = 0
        for row_index, row in enumerate(node["rows"]):
            children = [child for pa, action in zip(row, node["actions"], strict=True) if pa
                        for child, probability in action["transitions"] if probability]
            for choices in product(*(tables[child].values() for child in children)):
                candidate = model.combine(key, row_index, dict(zip(children, choices, strict=True)))
                combinations += 1
                old = retained.get(candidate.key())
                if old is None or (candidate.inverse, candidate.policy) < (old.inverse, old.policy):
                    retained[candidate.key()] = candidate
        tables[key] = retained
        counts[key] = {"combinations": combinations, "retained": len(retained)}
    return tables[model.root], counts


def risk(law, target, gram):
    require(len(law) == len(target) == len(gram), "Output risk dimension")
    require(all(x >= 0 for x in target) and sum(target) == 1, "External target law")
    difference = [p - q for p, q in zip(law, target, strict=True)]
    return sum(difference[i] * difference[j] * gram[i][j]
               for i in range(len(law)) for j in range(len(law)))


def psd_witness(gram):
    """Exact symmetric LDL elimination, including singular PSD matrices."""
    n = len(gram)
    require(n > 0 and all(len(row) == n for row in gram), "Gram shape")
    matrix = [[F(value) for value in row] for row in gram]
    require(all(matrix[i][j] == matrix[j][i] for i in range(n) for j in range(n)), "Nonsymmetric Gram")
    diagonal = []
    for i in range(n):
        pivot = matrix[i][i]
        require(pivot >= 0, "Gram is not positive semidefinite")
        diagonal.append(pivot)
        if pivot == 0:
            require(all(matrix[i][j] == 0 for j in range(i + 1, n)), "Zero PSD pivot has a nonzero row")
            continue
        for j in range(i + 1, n):
            for k in range(i + 1, n):
                matrix[j][k] -= matrix[j][i] * matrix[i][k] / pivot
    return tuple(diagonal)


def solve(model, target, gram, cap, expected_budget=None):
    diagonal = psd_witness(gram)
    require(len(target) == len(model.outputs), "Target does not match the complete output alphabet")
    if expected_budget is not None:
        require(len(expected_budget) == model.resources and min(expected_budget) >= 0,
                "Expected budget dimension or sign")
    objective = dict(target=list(map(str, target)), gram=[list(map(str, row)) for row in gram],
                     risk_cap=str(cap), expected_budget=None if expected_budget is None else list(map(str, expected_budget)),
                     preference_source_sha256=model.bindings["preference"])
    records, counts = frontier(model)
    feasible = []
    for record in records.values():
        value = risk(record.law, target, gram)
        if value <= cap and (expected_budget is None or all(
                c <= b for c, b in zip(record.cost, expected_budget, strict=True))):
            feasible.append((record.inverse, value, record.policy, record))
    require(feasible, "No feasible policy in the declared finite row family")
    _, value, _, best = min(feasible)
    completed = model.complete_policy(best)
    replay = model.evaluate(completed)
    require((replay.law, replay.cost, replay.inverse) == (best.law, best.cost, best.inverse),
            "Witness replay differs")
    archive = [record.serial() for _, record in sorted(records.items())]
    return {
        "schema": "hepta.harmonic-law-grid.certificate.v1",
        "model_sha256": model.sha256,
        "bindings": model.bindings,
        "objective": objective,
        "objective_sha256": digest(objective),
        "exact_gram_ldl_diagonal": list(map(str, diagonal)),
        "complete_policy_count": str(model.policy_count),
        "root_frontier_count": len(records),
        "feasible_frontier_count": len(feasible),
        "node_counts": counts,
        "frontier_sha256": digest(archive),
        "target": list(map(str, target)),
        "risk_cap": str(cap),
        "best_risk": str(value),
        "best": best.serial(),
        "complete_policy": completed,
        "inverse_lower": str(best.inverse),
        "inverse_upper": str(best.inverse),
        "finite_family_global_gap": "0",
        "continuous_policy_global_gap_claimed": False,
    }
