"""Exact laminar probability-mass LP and cached count-gap rows; no CDF calls."""
from fractions import Fraction

from strict_intervals import from_bounds, exp
from partition_rows import B, EPS, BINS, clipped, packed
from tighten_ttt_pairs import bound, need
from joint_prompt_codec import digest, finite_word, make_certificate

STEP_TAIL = 1200 * EPS * EPS + Fraction(3, 5 * (1 << 50))
GAP_TAIL = 1200 * EPS * EPS + Fraction(2, 5 * (1 << 50))


def leaf(name, mass, value):
    return {"name": name, "mass": mass, "value": value}


def branch(name, mass, children):
    return {"name": name, "mass": mass, "children": tuple(children)}


class ExactWords:
    """Only independent anchors are stored; all derived words are checked exactly."""
    def __init__(self):
        self.words, self.index, self.bytes = [], {}, 0

    def put(self, value):
        word = finite_word(value)
        if word not in self.index:
            need(self.bytes + len(word) <= 32 * 1024, "per-prompt exact-word dictionary cap")
            self.index[word] = len(self.words)
            self.words.append(word)
            self.bytes += len(word)
        return self.index[word]


def tree_bounds(root, words):
    """Solve one fixed tree twice with Fraction, then convert endpoints outward."""
    seen, leaves, nodes = set(), [], []

    def prepare(node, depth):
        need(depth <= 6 and len(nodes) < 128, "fixed tree depth/node cap")
        name, mass = node["name"], node["mass"]
        need(type(name) is str and 0 < len(name) <= 64 and name not in seen, "unique tree label")
        seen.add(name)
        need(0 <= mass.lo <= mass.hi <= 1, "probability-node mass")
        low, high = Fraction(mass.lo), Fraction(mass.hi)
        item = {"name": name, "lo": low, "hi": high}
        nodes.append(item)
        if "children" in node:
            need(set(node) == {"name", "mass", "children"}
                 and type(node["children"]) is tuple and node["children"], "tree branch")
            children = [prepare(c, depth + 1) for c in node["children"]]
            item["children"] = children
            item["lo"] = max(low, sum((c["lo"] for c in children), Fraction(0)))
            item["hi"] = min(high, sum((c["hi"] for c in children), Fraction(0)))
        else:
            need(set(node) == {"name", "mass", "value"} and len(leaves) < 80, "tree leaf")
            value = node["value"]
            need(0 <= value.lo <= value.hi, "nonnegative weighted child")
            item["weight"] = (Fraction(value.lo), Fraction(value.hi))
            item["index"] = len(leaves)
            leaves.append(item)
        need(item["lo"] <= item["hi"], "empty laminar mass domain")
        return item

    prepared = prepare(root, 0)
    need(leaves, "nonempty tree")

    def consume(segments, amount, allocation):
        kept, cost = [], Fraction(0)
        for capacity, weight, index in segments:
            used = min(amount, capacity)
            amount -= used
            allocation[index] += used
            cost += used * weight
            if used < capacity:
                kept.append((capacity - used, weight, index))
        need(amount == 0, "exact tree allocation incomplete")
        return kept, cost

    def limit(segments, amount):
        kept = []
        for capacity, weight, index in segments:
            used = min(amount, capacity)
            amount -= used
            if used:
                kept.append((used, weight, index))
        need(amount == 0, "exact tree capacity incomplete")
        return kept

    def optimize(reverse):
        allocation = [Fraction(0) for _ in leaves]
        endpoint = int(reverse)

        def visit(node):
            if "children" not in node:
                allocation[node["index"]] = node["lo"]
                weight = node["weight"][endpoint]
                return node["lo"] * weight, [
                    (node["hi"] - node["lo"], weight, node["index"])]
            costs, available = Fraction(0), []
            for child in node["children"]:
                cost, segments = visit(child)
                costs += cost
                available.extend(segments)
            available.sort(key=lambda s: ((-s[1] if reverse else s[1]), s[2]))
            minimum = sum((c["lo"] for c in node["children"]), Fraction(0))
            available, extra = consume(available, node["lo"] - minimum, allocation)
            return costs + extra, limit(available, node["hi"] - node["lo"])

        cost, segments = visit(prepared)
        if reverse:
            _, extra = consume(segments, prepared["hi"] - prepared["lo"], allocation)
            cost += extra

        node_masses = {}
        def validate(node):
            mass = (allocation[node["index"]] if "children" not in node else
                    sum((validate(c) for c in node["children"]), Fraction(0)))
            need(node["lo"] <= mass <= node["hi"], "allocation violates node mass")
            node_masses[node["name"]] = mass
            return mass

        mass = validate(prepared)
        need(mass == prepared["hi" if reverse else "lo"], "wrong root extremal mass")
        need(cost == sum((p * v["weight"][endpoint] for p, v in zip(allocation, leaves)), Fraction(0)),
             "exact tree cost mismatch")
        certificate = make_certificate(nodes, node_masses, cost, endpoint, words)
        return cost, certificate

    lower, lower_certificate = optimize(False)
    upper, upper_certificate = optimize(True)
    need(lower <= upper, "reversed tree objective")
    constraints = []
    for node in nodes:
        row = [node["name"], str(node["lo"]), str(node["hi"])]
        row.append([c["name"] for c in node["children"]] if "children" in node
                   else [str(w) for w in node["weight"]])
        constraints.append(row)
    return from_bounds(lower, upper), {
        "nodes": len(nodes), "leaves": len(leaves),
        "constraint_sha256": digest(constraints),
        "lower": lower_certificate, "upper": upper_certificate,
        "order": "preorder nodes; L/U use prepared exact bounds; I uses conservation/anchors",
    }


class CachedRow:
    """Recompose only values present in the original full-bin CDF cache."""
    def __init__(self, original, *, full, count_tails=False):
        need(type(count_tails) is bool, "explicit nested-count-tail mode")
        self.original, self.full = original, full
        self.gap, m, q = (bound(original[k]) for k in ("gap", "m", "q"))
        need(self.gap.lo > 0 and q.lo > 0, "positive original physical domain")
        need(not full or self.gap.hi <= 15, "conditional outside bound requires gap <=15")
        self.cache = {}
        for family, offset, argument, value in original["cdf"]:
            key = family, Fraction(offset)
            need(family in ("C", "D") and key not in self.cache, "original unique CDF cache")
            bound(argument)
            self.cache[key] = bound(value)
        need(len(self.cache) in (16, 83) and (not full or len(self.cache) == 83),
             "original marginal/full cache size")
        image_indices = tuple(range(8)) if full else ((0, 1, 2, 7) if count_tails else (0, 7))
        self.images = {n: exp(2 * m * (self.gap + n * B) / q) for n in image_indices}
        first_indices = (0, 1, 2, 7) if count_tails else (0, 7)
        first = {n: clipped(self.cdf("D", -n * B)
                 + self.images[n] * (1 - self.cdf("C", n * B))) for n in first_indices}
        self.mass = clipped(1 - first[7])
        self.plus = clipped(first[0] - first[7])
        self.count_tails = ({n: clipped(first[n - 1] - first[7]) for n in (2, 3)}
                            if count_tails else {})
        self.additional_image_exp = 2 if count_tails and not full else 0
        self.counts = [bound(x) for x in original["count_probabilities"]]
        need(len(self.counts) == 8, "original count0..7")
        if full:
            self.cells = [[self.bin(n, left, right) for left, right in BINS] for n in range(8)]
            self.retained = [self.bin(n, EPS, Fraction(29)) for n in range(8)]
            self.outside = [clipped(p - t, 0, GAP_TAIL) for p, t in zip(self.counts, self.retained)]

    def cdf(self, family, offset):
        need((family, Fraction(offset)) in self.cache, "uncached CDF argument forbidden")
        return self.cache[(family, Fraction(offset))]

    def bin(self, n, left, right):
        need(self.full and 0 <= n <= 7 and EPS <= left < right <= 29, "fixed cached bin")
        if n and left < B < right:
            return clipped(self.bin(n, left, B) + self.bin(n, B, right))
        second = self.images[n] * (self.cdf("C", right + n * B) - self.cdf("C", left + n * B))
        first = (self.cdf("D", right - n * B) - self.cdf("D", left - n * B)
                 if n == 0 or right <= B else self.images[n - 1] *
                 (self.cdf("C", right + (n - 2) * B) - self.cdf("C", left + (n - 2) * B)))
        return clipped(first - second)

    def count_partition(self, counts):
        need(len(counts) == 8, "same eight count subtrees")
        if self.count_tails:
            tail3 = branch("count3to7", self.count_tails[3], counts[3:])
            tail2 = branch("count2to7", self.count_tails[2], (counts[2], tail3))
            positive = (counts[1], tail2)
        else:
            positive = counts[1:]
        return branch("all", self.mass, (counts[0], branch("plus", self.plus, positive)))

    def count_tree(self, weights):
        need(len(weights) == 8, "eight count weights")
        nodes = [leaf("count" + str(n), p, w)
                 for n, (p, w) in enumerate(zip(self.counts, weights))]
        return self.count_partition(nodes)

    def continued_tree(self, constants, continuation, last):
        need(self.full and len(constants) == 8 and len(continuation) == 2 and len(last) == 9,
             "fixed 8-count/9-gap subtree")
        counts = []
        for n in range(8):
            values = [constants[n] + continuation[int(n > 0)] * w for w in last]
            bins = [leaf("n%d_bin%d" % (n, j), p, v)
                    for j, (p, v) in enumerate(zip(self.cells[n], values))]
            inside = branch("n%d_retained" % n, self.retained[n], bins)
            outside = leaf("n%d_outside" % n, self.outside[n], constants[n])
            counts.append(branch("n%d_total" % n, self.counts[n], (inside, outside)))
        return self.count_partition(counts)

    def audit(self):
        fields = {"gap": packed(self.gap), "count_mass": packed(self.mass),
                  "plus_mass": packed(self.plus), "full_cached_recomposition": self.full,
                  "nested_count_tail_bounds": {str(n): packed(v) for n, v in self.count_tails.items()},
                  "cached_image_exp_evaluations": len(self.images),
                  "additional_count_tail_image_exp_evaluations": self.additional_image_exp}
        if self.full:
            fields.update({"count_gap_cells": 72, "outside_bound_each": str(GAP_TAIL),
                "sum_outside_bound_not_enforced": str(GAP_TAIL),
                "recomposed_constraint_sha256": digest({
                    "count": [packed(x) for x in self.counts],
                    "cells": [[packed(x) for x in row] for row in self.cells],
                    "retained": [packed(x) for x in self.retained],
                    "outside": [packed(x) for x in self.outside]})})
        return fields
