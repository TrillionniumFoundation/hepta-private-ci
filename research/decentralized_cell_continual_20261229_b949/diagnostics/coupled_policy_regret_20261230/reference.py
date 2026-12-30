"""Independent coupled-policy regret reference; source publication is not a run.

Uses exact Fraction polygon clipping and 110-digit Decimal arithmetic. It never
imports a candidate runtime. This source was prepared without local AST or runs.
"""
import argparse
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import stat
import struct

SCALE = 1 << 256
CAP = 4 * SCALE
MAX_RECORD = 262144
MODES = ("direct", "coupled")
WORDS = {"delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
         "lambda": "3f747ae147ae147b", "beta": "3fb999999999999a",
         "M": "4010000000000000", "rate": "3fa0000000000000"}
OLD_LIMITS = {
    "endpoint_validations": 765, "node_validations": 127, "action_validations": 64,
    "child_validations": 512, "parent_checks": 126, "traversal_nodes": 127,
    "traversal_edges": 512, "policy_entries": 127, "binding_nodes": 127, "binding_actions": 64,
    "target_bindings": 64, "moment_boxes": 64, "feasibility_checks": 64,
    "risk_values": 128, "square_root_entries": 128, "inverse_entries": 64,
    "residual_edges": 1024, "residual_nodes": 127, "completed_actions": 64,
    "completed_nodes": 127, "finite_support_actions": 64, "finite_support_points": 512,
    "finite_support_segments": 448, "finite_extrema_segments": 448,
    "value_intersections": 127}
REFUSALS = [("R01", "reject"), ("R02", "reject"), ("R03", "reject"),
            ("R04", "late"), ("R04", "persistent"), ("R05", "work_cap")]


def decode(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError("duplicate reference-input JSON key")
            out[key] = value
        return out
    def reject(value):
        raise ValueError("nonfinite reference-input JSON: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)


def read_raw(path, maximum=MAX_RECORD):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= maximum:
            raise ValueError("bounded regular reference input required")
        raw = bytearray()
        while len(raw) <= maximum:
            part = os.read(fd, min(65536, maximum + 1 - len(raw)))
            if not part:
                break
            raw.extend(part)
        after = os.fstat(fd)
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        if identity(before) != identity(after) or len(raw) != before.st_size:
            raise ValueError("reference input changed while reading")
        return bytes(raw)
    finally:
        os.close(fd)


def fraction_word(word):
    return Fraction(*struct.unpack(">d", bytes.fromhex(word))[0].as_integer_ratio())


def decimal(value):
    if isinstance(value, Decimal):
        return value
    value = Fraction(value)
    return Decimal(value.numerator) / Decimal(value.denominator)


def ratio(value):
    denominator = units(value["denominator"])
    if denominator <= 0:
        raise ValueError("positive rational denominator required")
    return Fraction(units(value["numerator"]), denominator)


def units(value):
    if type(value) is not str or str(int(value)) != value:
        raise ValueError("canonical fixed-unit decimal string required")
    return int(value)


def fixed(value):
    value = Fraction(value) * SCALE
    return value.numerator // value.denominator, -((-value.numerator) // value.denominator)


def polygon(support, box):
    vertices = [(x, x * x) for x in sorted(set(support))]
    a, b, c, d = box
    if a > b or c > d:
        return []
    for p, q, r in ((1, 0, -a), (-1, 0, b), (0, 1, -c), (0, -1, d)):
        if not vertices:
            return []
        out, previous = [], vertices[-1]
        before = p * previous[0] + q * previous[1] + r
        for current in vertices:
            after = p * current[0] + q * current[1] + r
            if (before >= 0) != (after >= 0):
                t = before / (before - after)
                out.append(tuple(previous[k] + t * (current[k] - previous[k]) for k in (0, 1)))
            if after >= 0:
                out.append(current)
            previous, before = current, after
        vertices = out
    return list(dict.fromkeys(vertices))


def load_records(inputs, run):
    records, entered, metadata, retained = {}, {}, {}, {}
    for mode in MODES:
        directory = run / mode
        sequence = [(spec["id"], kind) for spec in inputs["trees"] for kind in ("bind", "residual")]
        if mode == "coupled":
            sequence += REFUSALS
        if len(sequence) != inputs["expected_calls"][mode]:
            raise ValueError("frozen expected call count differs")
        expected_files = {"ENTERED.json", "SUMMARY.json"}
        for number, (case, kind) in enumerate(sequence, 1):
            for suffix in ("entered", "returned"):
                expected_files.add(f"{number:03d}_{case}_{kind}.{suffix}.json")
        seal_raw = read_raw(directory / "SEAL.json")
        seal = decode(seal_raw)
        if set(seal) != {"sealed_before_reference_import", "files"} or seal["sealed_before_reference_import"] is not True:
            raise ValueError("capture is not sealed before reference")
        if set(seal["files"]) != expected_files or {p.name for p in directory.iterdir()} != expected_files | {"SEAL.json"}:
            raise ValueError("exact sealed capture roster differs")
        values, total = {}, 0
        retained[(mode, "SEAL.json")] = (len(seal_raw), hashlib.sha256(seal_raw).hexdigest())
        for name, pin in seal["files"].items():
            raw = read_raw(directory / name)
            total += len(raw)
            if set(pin) != {"bytes", "sha256"} or type(pin["bytes"]) is not int or len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
                raise ValueError("sealed capture bytes differ: " + name)
            retained[(mode, name)] = (pin["bytes"], pin["sha256"])
            values[name] = decode(raw)
        if total > 16 * 1024 * 1024:
            raise ValueError("sealed capture total byte limit exceeded")
        metadata[mode] = (values["ENTERED.json"], values["SUMMARY.json"])
        for number, (case, kind) in enumerate(sequence, 1):
            prefix = f"{number:03d}_{case}_{kind}"
            before, after = values[prefix + ".entered.json"], values[prefix + ".returned.json"]
            if (before["case"], before["kind"], after["case"], after["kind"]) != (case, kind, case, kind):
                raise ValueError("sealed call identity differs")
            records[(mode, case, kind)], entered[(mode, case, kind)] = after, before
    return records, entered, metadata, retained


class Reference:
    def __init__(self, inputs):
        self.inputs = inputs
        self.beta, self.rho, self.lam = (decimal(fraction_word(WORDS[k])) for k in ("beta", "rho", "lambda"))
        self.exact_C = 1 / (1 + fraction_word(WORDS["rho"]) - fraction_word(WORDS["lambda"]))
        self.C = decimal(self.exact_C)
        self.Clo, self.Chi = fixed(self.exact_C)
        self.tol = Decimal(inputs["containment_tolerance"])
        self.slack, self.strict = Decimal(inputs["directed_slack"]), Decimal(inputs["strict_width_threshold"])
        self.checks, self.trees = [], []
        self.inverse_calls = self.h_calls = self.bisections = 0

    def check(self, case, condition, passed, details=None):
        self.checks.append(dict(case=case, condition=condition, passed=bool(passed), details=details))

    def h(self, x):
        self.h_calls += 1
        return (1 + self.rho) * x + self.lam * ((x.exp() + (-x).exp()) / 2).ln()

    def inverse(self, target):
        self.inverse_calls += 1
        lo, hi = Decimal(-4), Decimal(0)
        if not self.h(lo) <= target <= self.h(hi):
            raise ValueError("independent target outside fixed inverse domain")
        if target == 0:
            return hi
        for _ in range(320):
            mid = (lo + hi) / 2
            if self.h(mid) < target:
                lo = mid
            else:
                hi = mid
            self.bisections += 1
        return (lo + hi) / 2

    def phi(self, mean, second):
        if isinstance(mean, Fraction) and isinstance(second, Fraction):
            variance = decimal(second - mean * mean)
        else:
            mean, second = decimal(mean), decimal(second)
            variance = second - mean * mean
            if -Decimal("1e-100") < variance < 0:
                variance = Decimal(0)
        if variance < 0:
            raise ArithmeticError("independent feasible variance is negative")
        return decimal(mean) - self.beta * ((1 + variance).sqrt() - 1)

    def bounds(self, support, box, fee):
        vertices = polygon(support, box)
        if not vertices:
            raise ValueError("positive tree has empty independent finite hull")
        values = [self.phi(x, y) for x, y in vertices]
        lower, upper = min(values), max(values)
        for left, right in zip(vertices, vertices[1:] + vertices[:1]):
            value = self.phi(*tuple((left[i] + right[i]) / 2 for i in (0, 1)))
            if not lower - self.tol <= value <= upper + self.tol:
                raise ArithmeticError("independent edge midpoint exceeds vertex extrema")
        if not 0 <= fee[0] <= fee[1] <= Fraction(1, 32):
            raise ValueError("frozen actual fee must be in the effective M4 range")
        rhs = lower - decimal(fee[1]), upper - decimal(fee[0])
        return dict(phi=(lower, upper), rhs=rhs,
                    value=(self.inverse(rhs[0]), self.inverse(rhs[1])), vertices=vertices, support=support)

    def interval(self, case, label, observed, lower, upper):
        lo, hi = units(observed["lo_units"]), units(observed["hi_units"])
        self.check(case, label + " fixed interval encoding", set(observed) ==
            {"lo_units", "hi_units", "denominator_bits", "width_units"}
            and type(observed["denominator_bits"]) is int and observed["denominator_bits"] == 256
            and units(observed["width_units"]) == hi - lo and lo <= hi)
        left, right = Decimal(lo) / SCALE, Decimal(hi) / SCALE
        self.check(case, label + " outward enclosure", left <= lower + self.tol and right >= upper - self.tol)
        self.check(case, label + " directed slack", abs(left - lower) <= self.slack and abs(right - upper) <= self.slack)
        return lo, hi

    def backup(self, case, observed, expected):
        self.interval(case, "phi minimum", observed["phi_min"], expected["phi"][0], expected["phi"][0])
        self.interval(case, "phi maximum", observed["phi_max"], expected["phi"][1], expected["phi"][1])
        self.interval(case, "rhs", observed["rhs"], *expected["rhs"])
        result = self.interval(case, "backup", observed["value"], *expected["value"])
        vertices, actual = expected["vertices"], observed["finite_moment_set"]
        lo, hi = min(x for x, _ in vertices), max(x for x, _ in vertices)
        self.check(case, "independent clipped polygon extrema", tuple(ratio(actual[k]) for k in
            ("minimum_mean", "maximum_mean", "second_at_phi_min", "second_at_phi_max")) ==
            (lo, hi, max(y for x, y in vertices if x == lo), min(y for x, y in vertices if x == hi)))
        self.check(case, "full ordered child support", [ratio(x) for x in actual["ordered_child_critics"]] == list(expected["support"]))
        return result


    def oracle(self, spec):
        values, active = {}, set()
        policy = spec["expected_finite_policy"]
        def solve(index, level=0):
            if index in active or index in values:
                raise ValueError("reference input must be a nonshared history tree")
            active.add(index)
            node, actions = spec["nodes"][index], []
            critic = decimal(node["critic"])
            if level > spec["maximum_depth"] or (node["actions"] and level == spec["maximum_depth"]):
                raise ValueError("reference history exceeds frozen depth")
            if not node["actions"]:
                lo, hi = map(decimal, node["terminal"])
                if not -4 <= lo <= hi <= 0:
                    raise ValueError("actual terminal must lie in the effective M4 range")
                value = dict(plus=min(Decimal(4), max(Decimal(0), hi - critic)),
                    minus=min(Decimal(4), max(Decimal(0), critic - lo)),
                    optimal=(lo + hi) / 2, policy=(lo + hi) / 2, U=hi, L=lo, actions=[])
            else:
                for ordinal, action in enumerate(node["actions"]):
                    children = [solve(k, level + 1) for k in action["children"]]
                    support = tuple(Fraction(spec["nodes"][k]["critic"]) for k in action["children"])
                    box, fee = (tuple(map(Fraction, action[k])) for k in ("box", "fee"))
                    expected = self.bounds(support, box, fee)
                    probabilities = tuple(map(Fraction, action["probabilities"]))
                    if len(probabilities) != len(children) or sum(probabilities) != 1 or any(p < 0 for p in probabilities):
                        raise ValueError("fixed actual finite probability law differs")
                    mean = sum(p * x for p, x in zip(probabilities, support, strict=True))
                    second = sum(p * x * x for p, x in zip(probabilities, support, strict=True))
                    self.check(spec["id"], f"actual critic moments inside action {index}/{ordinal}",
                               box[0] <= mean <= box[1] and box[2] <= second <= box[3])
                    actual = {}
                    for kind in ("optimal", "policy"):
                        xs = [c[kind] for c in children]
                        mu = sum(decimal(p) * x for p, x in zip(probabilities, xs, strict=True))
                        sq = sum(decimal(p) * x * x for p, x in zip(probabilities, xs, strict=True))
                        actual[kind] = self.inverse(self.phi(mu, sq) - decimal(fee[0]))
                    actions.append(dict(backup=expected, plus=max(c["plus"] for c in children),
                        minus=max(c["minus"] for c in children),
                        child_regret=max(c["coupled_gap"] for c in children), **actual))
                selected = actions[policy[index]]
                upper = max(a["backup"]["value"][1] + self.C * a["plus"] for a in actions)
                lower = selected["backup"]["value"][0] - self.C * selected["minus"]
                value = dict(plus=min(Decimal(4), max(Decimal(0), upper - critic)),
                    minus=min(Decimal(4), max(Decimal(0), critic - lower)),
                    optimal=max(a["optimal"] for a in actions), policy=selected["policy"],
                    U=upper, L=lower, actions=actions)
            value["anchor_upper"] = min(Decimal(0), critic + value["plus"])
            value["anchor_lower"] = max(Decimal(-4), critic - value["minus"])
            value["anchor_gap"] = min(Decimal(4), value["plus"] + value["minus"])
            value["upper"] = min(Decimal(0), value["anchor_upper"], value["U"])
            value["lower"] = max(Decimal(-4), value["anchor_lower"], value["L"])
            value["gap"] = (Decimal(0) if not node["actions"] else
                            min(value["anchor_gap"], value["upper"] - value["lower"]))
            if node["actions"]:
                selected = actions[policy[index]]
                candidates = [self.C * selected["child_regret"]]
                for ordinal, action in enumerate(actions):
                    if ordinal != policy[index]:
                        candidates.append(action["backup"]["value"][1] - selected["backup"]["value"][0]
                            + self.C * (action["plus"] + selected["minus"]))
                value["action_gap"] = min(Decimal(4), max(candidates))
            else:
                value["action_gap"] = Decimal(0)
            value["coupled_gap"] = min(value["gap"], value["action_gap"])
            value["level"] = level
            active.remove(index)
            values[index] = value
            return value
        solve(0)
        if len(values) != len(spec["nodes"]):
            raise ValueError("reference input contains unreachable nodes")
        return values

    def scalar_bounds(self, case, label, low, high, expected_low, expected_high):
        self.check(case, label + " ordered and outward", low <= high
            and Decimal(low) / SCALE <= expected_low + self.tol
            and Decimal(high) / SCALE >= expected_high - self.tol)
        self.check(case, label + " directed slack",
            abs(Decimal(low) / SCALE - expected_low) <= self.slack
            and abs(Decimal(high) / SCALE - expected_high) <= self.slack)


    def tree(self, spec, records):
        case, expected = spec["id"], self.oracle(spec)
        results = {mode: records[(mode, case, "residual")]["result"] for mode in MODES}
        if any(result is None for result in results.values()):
            self.check(case, "both positive residual results present", False)
            return
        old, new = results["direct"], results["coupled"]
        common = ("task_sha256", "critic_sha256", "profile_words", "contraction", "policy_rule",
            "maximum_depth", "node_count", "action_count", "policy", "denominator_bits",
            "conditional_on_all_supplied_bounds", "natural_population_coverage", "actual_host_fee", "authority")
        self.check(case, "unchanged result identity and policy", all(old[k] == new[k] for k in common))
        for mode, result in results.items():
            label = case + ":" + mode
            namespace = ("hepta.complete-critic-finite-support-direct-value-bounds.v1" if mode == "direct"
                         else "hepta.complete-critic-finite-support-coupled-regret.v1")
            self.check(label, "schema and complete shape", result["schema"] == namespace
                and result["node_count"] == len(spec["nodes"]) == len(result["nodes"])
                and result["maximum_depth"] == spec["maximum_depth"]
                and result["action_count"] == sum(len(n["actions"]) for n in spec["nodes"])
                and result["denominator_bits"] == 256 and result["conditional_on_all_supplied_bounds"] is True
                and result["profile_words"] == WORDS)
            self.check(label, "frozen complete policy", result["policy"] == spec["expected_finite_policy"])
            self.check(label, "root record binding", result["root"] == result["nodes"][0]
                and result["regret_upper_units"] == result["root"]["root_or_subtree_regret_upper_units"])
            observed_C = self.interval(label, "contraction", result["contraction"], self.C, self.C)
            self.check(label, "exact directed contraction", observed_C == (self.Clo, self.Chi))
            self.check(label, "whole critic binding", result["critic_sha256"] ==
                       records[(mode, case, "bind")]["result"]["critic_sha256"])

        def weighted(error):
            if not 0 <= error <= CAP:
                raise ValueError("nonnegative bounded child error required")
            return (self.Chi * error + SCALE - 1) // SCALE

        grid = {}
        def exact_coupled(index):
            if index in grid:
                return grid[index]
            node, row = spec["nodes"][index], old["nodes"][index]
            if not node["actions"]:
                answer = dict(regret=0, action_gap=0, selected_gap=0)
            else:
                choices = []
                for ordinal, action in enumerate(node["actions"]):
                    children = [exact_coupled(child) for child in action["children"]]
                    ep = max(units(old["nodes"][child]["E_plus"]["hi_units"]) for child in action["children"])
                    em = max(units(old["nodes"][child]["E_minus"]["hi_units"]) for child in action["children"])
                    q = row["actions"][ordinal]["backup"]["value"]
                    choices.append(dict(lower=units(q["lo_units"]) - weighted(em),
                        upper=units(q["hi_units"]) + weighted(ep),
                        selected_gap=weighted(max(child["regret"] for child in children))))
                selected = spec["expected_finite_policy"][index]
                selected_gap = choices[selected]["selected_gap"]
                candidates = [selected_gap]
                candidates.extend(choice["upper"] - choices[selected]["lower"]
                    for ordinal, choice in enumerate(choices) if ordinal != selected)
                action_gap = min(CAP, max(candidates))
                direct_gap = units(row["root_or_subtree_regret_upper_units"])
                if not 0 <= direct_gap <= CAP:
                    raise ValueError("bounded original direct regret required")
                answer = dict(regret=min(direct_gap, action_gap), action_gap=action_gap,
                              selected_gap=selected_gap)
            grid[index] = answer
            return answer
        exact_coupled(0)
        self.check(case, "exact coupled recursion covers the full history", len(grid) == len(spec["nodes"]))

        common_node = ("node", "level", "critic", "selected_action", "actions", "terminal",
            "E_plus", "E_minus", "policy_lower_units", "optimal_upper_units",
            "critic_anchor_bounds", "direct_propagated_bounds")
        node_regrets = []
        for index, node in enumerate(spec["nodes"]):
            a, b, truth = old["nodes"][index], new["nodes"][index], expected[index]
            label = case + ":node" + str(index)
            self.check(label, "all prior value and node evidence identical",
                       all(a[k] == b[k] for k in common_node))
            vlow, vhigh = fixed(Fraction(node["critic"]))
            plus, minus = units(a["E_plus"]["hi_units"]), units(a["E_minus"]["hi_units"])
            anchor = {"policy_lower_units": str(max(-CAP, vlow - minus)),
                      "optimal_upper_units": str(min(0, vhigh + plus)),
                      "regret_upper_units": str(min(CAP, plus + minus))}
            self.check(label, "retained critic anchor exactly recomputed",
                       a["critic_anchor_bounds"] == b["critic_anchor_bounds"] == anchor)
            if node["actions"]:
                choices = []
                for ordinal, action in enumerate(node["actions"]):
                    ep = max(units(old["nodes"][child]["E_plus"]["hi_units"]) for child in action["children"])
                    em = max(units(old["nodes"][child]["E_minus"]["hi_units"]) for child in action["children"])
                    q = a["actions"][ordinal]["backup"]["value"]
                    choices.append((units(q["lo_units"]) - weighted(em),
                                    units(q["hi_units"]) + weighted(ep)))
                selected = spec["expected_finite_policy"][index]
                direct_low, direct_high = choices[selected][0], max(x[1] for x in choices)
                independent_choice = (max(range(len(choices)), key=lambda j:
                    units(a["actions"][j]["backup"]["value"]["lo_units"])) if spec["policy"] is None
                    else spec["policy"][index])
                self.check(label, "original selected action rule", a["selected_action"] == selected == independent_choice)
                expected_plus = min(CAP, max(0, direct_high - vlow))
                expected_minus = min(CAP, max(0, vhigh - direct_low))
            else:
                lo, hi = map(Fraction, node["terminal"])
                direct_low, direct_high = fixed(lo)[0], fixed(hi)[1]
                expected_plus = min(CAP, max(0, direct_high - vlow))
                expected_minus = min(CAP, max(0, vhigh - direct_low))
                self.check(label, "terminal policy is empty", a["selected_action"] is None and not a["actions"])
            self.check(label, "original E recurrence in exact units", (plus, minus) == (expected_plus, expected_minus))
            clipped_low, clipped_high = max(-CAP, direct_low), min(0, direct_high)
            self.check(label, "direct recovery still uses untruncated residuals", a["direct_propagated_bounds"] ==
                {"policy_lower_units": str(clipped_low), "optimal_upper_units": str(clipped_high)})
            low = max(units(anchor["policy_lower_units"]), clipped_low)
            high = min(units(anchor["optimal_upper_units"]), clipped_high)
            direct_gap = 0 if not node["actions"] else min(units(anchor["regret_upper_units"]), high - low)
            self.check(label, "unchanged exact direct intersection", low <= high
                and a["policy_lower_units"] == str(low) and a["optimal_upper_units"] == str(high)
                and a["root_or_subtree_regret_upper_units"] == str(direct_gap)
                and b["direct_interval_regret_upper_units"] == str(direct_gap))
            exact = grid[index]
            self.check(label, "exact directed coupled action and minimum",
                b["coupled_action_regret_upper_units"] == str(exact["action_gap"])
                and b["root_or_subtree_regret_upper_units"] == str(exact["regret"])
                and 0 <= exact["regret"] <= direct_gap <= CAP)
            self.check(label, "independent high precision coupled action formula",
                abs(Decimal(exact["action_gap"]) / SCALE - truth["action_gap"]) <= self.slack)
            self.scalar_bounds(label, "direct propagated value", clipped_low, clipped_high,
                               max(Decimal(-4), truth["L"]), min(Decimal(0), truth["U"]))
            for mode, row in (("direct", a), ("coupled", b)):
                item = label + ":" + mode
                self.check(item, "node index and critic grid", row["node"] == index and row["level"] == truth["level"]
                    and (units(row["critic"]["lo_units"]), units(row["critic"]["hi_units"])) == (vlow, vhigh))
                self.interval(item, "critic", row["critic"], decimal(node["critic"]), decimal(node["critic"]))
                self.interval(item, "E plus", row["E_plus"], Decimal(0), truth["plus"])
                self.interval(item, "E minus", row["E_minus"], Decimal(0), truth["minus"])
                for ordinal, action in enumerate(truth["actions"]):
                    self.backup(item + ":action" + str(ordinal), row["actions"][ordinal]["backup"], action["backup"])
                if not node["actions"]:
                    self.interval(item, "terminal payoff", row["terminal"]["payoff"], *map(decimal, node["terminal"]))
                low, high = units(row["policy_lower_units"]), units(row["optimal_upper_units"])
                observed_gap = units(row["root_or_subtree_regret_upper_units"])
                self.scalar_bounds(item, "reported unchanged values", low, high, truth["lower"], truth["upper"])
                self.check(item, "true same-world finite law enclosed", Decimal(low) / SCALE <= truth["policy"] + self.tol
                    and Decimal(high) / SCALE >= truth["optimal"] - self.tol
                    and Decimal(observed_gap) / SCALE >= truth["optimal"] - truth["policy"] - self.tol)
                formula_gap = truth["gap"] if mode == "direct" else truth["coupled_gap"]
                self.check(item, "regret range and independent formula", 0 <= observed_gap <= CAP
                    and abs(Decimal(observed_gap) / SCALE - formula_gap) <= self.slack)
            node_regrets.append(dict(node=index, actual_regret=str(truth["optimal"] - truth["policy"]),
                direct_bound_units=a["root_or_subtree_regret_upper_units"],
                coupled_bound_units=b["root_or_subtree_regret_upper_units"],
                selected_branch_bound_units=str(exact["selected_gap"])))
        old_gap, new_gap = (Decimal(units(results[mode]["regret_upper_units"])) / SCALE for mode in MODES)
        truth = expected[0]
        self.trees.append(dict(case=case, node_count=len(spec["nodes"]), policy=new["policy"],
            actual_root_policy_value=str(truth["policy"]), actual_root_optimal_value=str(truth["optimal"]),
            actual_root_regret=str(truth["optimal"] - truth["policy"]),
            direct_root_regret_bound=str(old_gap), coupled_root_regret_bound=str(new_gap),
            direct_root_regret_units=old["regret_upper_units"], coupled_root_regret_units=new["regret_upper_units"],
            strict_reduction=old_gap - new_gap > self.strict, node_regrets=node_regrets))


    def audit_calls(self, records, entered, metadata, input_raw, manifest_raw, outer):
        source_digest = hashlib.sha256(manifest_raw).hexdigest()
        input_digest = hashlib.sha256(input_raw).hexdigest()
        input_blob = hashlib.sha1(b"blob " + str(len(input_raw)).encode() + b"\0" + input_raw).hexdigest()
        self.check("GLOBAL", "frozen category sums", sum(OLD_LIMITS.values()) == 6004
            and sum(OLD_LIMITS.values()) + 127 + 512 == 6643)
        for mode in MODES:
            header, summary = metadata[mode]
            selected = {key: value for key, value in records.items() if key[0] == mode}
            self.check(mode, "sealed source and input binding", header["mode"] == mode
                and header["reference_imported"] is False and header["source_commit"] == outer["source_commit"]
                and header["source_manifest_sha256"] == source_digest == outer["source_manifest_sha256"]
                and header["input_sha256"] == input_digest
                and header["input_git_blob"] == input_blob == outer["input_git_blob"])
            self.check(mode, "captured summary counts", summary["calls"] == len(selected) == self.inputs["expected_calls"][mode]
                and summary["statuses"] == dict(Counter(r["attempt"]["status"] for r in selected.values()))
                and summary["inverse_entries"] == sum(r["attempt"]["categories"]["inverse_entries"] for r in selected.values())
                and summary["completed_actions"] == sum(r["attempt"]["categories"]["completed_actions"] for r in selected.values())
                and summary["all_expected_results_claimed"] is False)
            self.check(mode, "no hidden model native or training work", all(header[k] == summary[k] == 0
                       for k in ("model_forwards", "native_runs", "training_runs")))
        for key, record in records.items():
            mode, case, kind = key
            label, a = ":".join(key), record["attempt"]
            limits = dict(OLD_LIMITS, **({"regret_nodes": 127, "selected_regret_edges": 512}
                                       if mode == "coupled" else {}))
            self.check(label, "exact attempted-work contract", a["limits"] == limits
                and set(a["categories"]) == set(limits) and a["total_limit"] == 8192
                and all(type(x) is int and x >= 0 for x in a["categories"].values())
                and a["attempted_units"] == sum(a["categories"].values())
                and a["failure_tick_includes_rejected_attempt"] is True)
            self.check(label, "fresh entered attempt", entered[key]["attempt_before"]["status"] == "CREATED"
                and entered[key]["attempt_before"]["attempted_units"] == 0
                and all(x == 0 for x in entered[key]["attempt_before"]["categories"].values()))
            self.check(label, "retained arithmetic and authority", a["arithmetic_retention_error"] is None
                and type(a["arithmetic_work"]) is dict and a["authority"] == "DENY_ALL"
                and a["actual_host_fee"] is None and a["whole_cpu_or_native_W_measure"] is False)
            self.check(label, "inverse accounting", a["arithmetic_work"]["elementary"]["inverse_calls"] == a["categories"]["inverse_entries"])
            if record["result"] is not None:
                r = record["result"]
                self.check(label, "complete result within existing work limits", a["status"] == "COMPLETE"
                    and record["failure"] is None and all(a["categories"][k] <= limits[k] for k in limits)
                    and a["attempted_units"] <= 8192 and r["authority"] == "DENY_ALL"
                    and r["actual_host_fee"] is None and r["natural_population_coverage"] is None)
        for spec in self.inputs["trees"]:
            for kind in ("bind", "residual"):
                keys = [(mode, spec["id"], kind) for mode in MODES]
                left, right = (records[key] for key in keys)
                a, b = left["attempt"], right["attempt"]
                self.check(spec["id"], kind + " original category counts identical",
                    a["categories"] == {k: v for k, v in b["categories"].items()
                                        if k not in ("regret_nodes", "selected_regret_edges")})
                extra_nodes = len(spec["nodes"]) if kind == "residual" else 0
                selected_edges = sum(len(node["actions"][spec["expected_finite_policy"][index]]["children"])
                    for index, node in enumerate(spec["nodes"]) if node["actions"])
                extra_edges = selected_edges if kind == "residual" else 0
                self.check(spec["id"], kind + " only exact new coupled work",
                    b["categories"]["regret_nodes"] == extra_nodes
                    and b["categories"]["selected_regret_edges"] == extra_edges
                    and b["categories"]["value_intersections"] == extra_nodes
                    and b["attempted_units"] == a["attempted_units"] + extra_nodes + extra_edges)
                self.check(spec["id"], kind + " all expensive arithmetic identical", a["arithmetic_work"] == b["arithmetic_work"])
                self.check(spec["id"], kind + " original entered input retained", all(entered[key]["input"] == spec for key in keys))
                self.check(spec["id"], kind + " positive calls completed", all(records[key]["result"] is not None
                    and records[key]["failure"] is None and records[key]["attempt"]["status"] == "COMPLETE" for key in keys))
                if kind == "bind":
                    self.check(spec["id"], "binding output unchanged and not a value", left["result"] == right["result"]
                        and left["result"] is not None and left["result"]["value"] is None
                        and left["result"]["moment_or_fee_validation_performed"] is False)

    def refusals(self, records):
        statuses = ("UNKNOWN_INPUT", "INPUT_REJECTED", "EMPTY_MOMENT_SET", "TIMED_OUT", "TIMED_OUT", "WORK_LIMIT")
        for (case, kind), status in zip(REFUSALS, statuses, strict=True):
            record = records[("coupled", case, kind)]
            a, failure = record["attempt"], record["failure"]
            self.check(case, kind + " expected refusal", a["status"] == status)
            self.check(case, kind + " no partial value or policy", record["result"] is None
                and failure is not None and all(failure[k] is None for k in ("root", "policy", "gap")))
            if (case, kind) != ("R04", "late"):
                self.check(case, kind + " no inverse work", a["categories"]["inverse_entries"] == 0)
        late = records[("coupled", "R04", "late")]["attempt"]
        self.check("R04", "late failure retains actual completed inverse", late["categories"]["inverse_entries"] == 1
            and late["categories"]["completed_actions"] == 1 and late["categories"]["value_intersections"] > 0
            and late["categories"]["regret_nodes"] > 0 and late["categories"]["selected_regret_edges"] > 0
            and late["arithmetic_work"]["elementary"]["inverse_calls"] == 1 and late["deadline_expired"] is True)
        persistent = records[("coupled", "R04", "persistent")]["attempt"]
        self.check("R04", "same persistent deadline performs no new work", persistent["deadline_expired"] is True
            and persistent["attempted_units"] == 0
            and all(v == 0 for group in persistent["arithmetic_work"].values() for v in group.values()))
        cap = records[("coupled", "R05", "work_cap")]["attempt"]
        self.check("R05", "128th genuine attempted regret tick retained", cap["categories"]["regret_nodes"] == 128
            and cap["limits"]["regret_nodes"] == 127 and cap["attempted_units"] == 128
            and all(v == 0 for k, v in cap["categories"].items() if k != "regret_nodes"))


parser = argparse.ArgumentParser()
parser.add_argument("--run", type=Path, required=True)
args = parser.parse_args()
HERE = Path(__file__).resolve().parent
input_raw = read_raw(HERE / "INPUTS.json")
manifest_raw = read_raw(HERE / "SOURCE_MANIFEST.json")
inputs = decode(input_raw)
outer = decode(read_raw(args.run / "ENTERED.json"))
records, entered, metadata, retained = load_records(inputs, args.run)

with localcontext() as context:
    context.prec = inputs["reference_decimal_digits"]
    ref = Reference(inputs)
    ref.check("GLOBAL", "frozen reference precision and controlled work", context.prec == 110
        and inputs["model_forwards"] == inputs["native_runs"] == inputs["training_runs"] == 0)
    beta, rho, lam = (fraction_word(WORDS[k]) for k in ("beta", "rho", "lambda"))
    ref.check("GLOBAL", "M4 monotonicity contraction and inverse-image conditions",
        0 <= 4 * beta < 1 and 0 < ref.exact_C <= 1 and 4 * (rho - lam) >= Fraction(1, 32))
    ref.audit_calls(records, entered, metadata, input_raw, manifest_raw, outer)
    for spec in inputs["trees"]:
        ref.tree(spec, records)
    ref.refusals(records)
    comparisons = {row["case"]: row for row in ref.trees}
    ref.check("GLOBAL", "all eight frozen trees compared", set(comparisons) == {row["id"] for row in inputs["trees"]}
              and len(comparisons) == 8)
    ref.check("GLOBAL", "fixed public call roster", inputs["expected_calls"] == {"direct": 16, "coupled": 22})
    for case in inputs["required_exact_zero_root_regret"]:
        if case not in comparisons:
            ref.check(case, "positive root comparison available", False)
            continue
        ref.check(case, "exact integer zero coupled root regret",
                  units(comparisons[case]["coupled_root_regret_units"]) == 0)
    tie_case = inputs["required_tie_regret_rounding_case"]
    tie = comparisons.get(tie_case)
    tie_tolerance = Decimal(inputs["tie_regret_upper_tolerance"])
    ref.check(tie_case, "tie retains the declared inverse rounding tolerance",
        tie is not None and tie_tolerance == ref.slack
        and Decimal(tie["coupled_root_regret_bound"]) <= tie_tolerance)
    bad = comparisons.get(inputs["required_actual_nonzero_regret_case"])
    if bad is None:
        ref.check("T03", "positive suboptimal comparison available", False)
    else:
        actual_gap = Decimal(bad["actual_root_regret"])
        reported_gap = Decimal(bad["coupled_root_regret_bound"])
        ref.check(bad["case"], "suboptimal policy has positive genuine controlled regret",
                  actual_gap > ref.strict and reported_gap > ref.strict)
        ref.check(bad["case"], "coupled gap matches genuine controlled regret",
                  abs(reported_gap - actual_gap) <= ref.slack)
    descendant_case = inputs["required_descendant_nonzero_regret_case"]
    descendant = comparisons.get(descendant_case)
    descendant_result = records[("coupled", descendant_case, "residual")]["result"]
    if descendant is None or descendant_result is None:
        ref.check(descendant_case, "downstream-policy comparison available", False)
    else:
        child = descendant_result["nodes"][1]
        child_gap = units(child["root_or_subtree_regret_upper_units"])
        root_gap = units(descendant_result["regret_upper_units"])
        expected_selected = (ref.Chi * child_gap + SCALE - 1) // SCALE
        ref.check(descendant_case, "single-action root preserves bad descendant regret",
            Decimal(descendant["actual_root_regret"]) > ref.strict
            and Decimal(descendant["node_regrets"][1]["actual_regret"]) > ref.strict
            and child_gap > 0 and root_gap > 0)
        ref.check(descendant_case, "root selected-action multiplier is exact upward rounding",
            descendant_result["root"]["coupled_action_regret_upper_units"] == str(min(CAP, expected_selected))
            and root_gap == min(units(descendant_result["root"]["direct_interval_regret_upper_units"]),
                                expected_selected))
    single = comparisons.get("T04")
    ref.check("T04", "sole-action tree removes real old interval slack",
        single is not None and units(single["coupled_root_regret_units"]) == 0
        and Decimal(single["actual_root_regret"]) == 0
        and Decimal(single["direct_root_regret_bound"]) > ref.strict)
    improvements = sum(row["strict_reduction"] for row in ref.trees)
    ref.check("GLOBAL", "frozen minimum strict root regret reduction",
        inputs["minimum_strict_root_regret_reductions"] == 1
        and improvements >= inputs["minimum_strict_root_regret_reductions"])
    terminal_result = records[("coupled", "T07", "residual")]["result"]
    terminal = None if terminal_result is None else terminal_result["root"]
    ref.check("T07", "shared-payoff zero regret retains nondegenerate value interval",
        terminal is not None and terminal["root_or_subtree_regret_upper_units"] == "0"
        and terminal["policy_lower_units"] == str(-3 * SCALE)
        and terminal["optimal_upper_units"] == str(-2 * SCALE))
    for (mode, name), (size, pin) in retained.items():
        raw = read_raw(args.run / mode / name)
        ref.check("SEAL", mode + ":" + name + " unchanged during reference",
                  len(raw) == size and hashlib.sha256(raw).hexdigest() == pin)
    for mode in MODES:
        ref.check("SEAL", mode + " unchanged file roster", {p.name for p in (args.run / mode).iterdir()} ==
                  {name for retained_mode, name in retained if retained_mode == mode})
    output = dict(schema="hepta.coupled-policy-regret-independent-result.v1",
        passed=all(row["passed"] for row in ref.checks), checks=len(ref.checks),
        checks_passed=sum(row["passed"] for row in ref.checks),
        failed_checks=[row for row in ref.checks if not row["passed"]],
        strict_root_regret_reductions=improvements, tree_comparisons=ref.trees,
        expected_calls=inputs["expected_calls"], actual_retained_calls=dict(Counter(key[0] for key in records)),
        representative_terminal_rule="one shared midpoint in each frozen terminal interval; full interval also checked",
        representative_fee_rule="same frozen lower fee for optimal and policy; whole fee interval bounds also checked",
        reference_work=dict(decimal_digits=context.prec, inverse_calls=ref.inverse_calls,
                            h_evaluations=ref.h_calls, bisection_steps=ref.bisections),
        fixed_denominator_bits=256, model_forwards=0, native_runs=0, training_runs=0,
        natural_population_coverage=None, actual_host_fee=None, authority="DENY_ALL")
    with (args.run / "REFERENCE_CHECKS.jsonl").open("x") as stream:
        for row in ref.checks:
            raw = json.dumps(row, sort_keys=True, allow_nan=False) + "\n"
            if len(raw.encode()) > MAX_RECORD:
                raise ValueError("independent reference record limit exceeded")
            stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    with (args.run / "REFERENCE_RESULT.json").open("x") as stream:
        json.dump(output, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({key: value for key, value in output.items() if key != "tree_comparisons"},
                     sort_keys=True, allow_nan=False))
    raise SystemExit(0 if output["passed"] else 1)
