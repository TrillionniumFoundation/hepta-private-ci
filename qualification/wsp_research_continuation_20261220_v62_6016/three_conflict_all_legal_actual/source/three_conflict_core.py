"""All-legal-action envelope residuals at exactly three saved conflicts.
Source only until the separately frozen caller dispatches. No work on import.
"""
from fractions import Fraction
import math

LAWS = ("independent", "learned")
TERMINAL = (0, 4, 5)
FIXED = {"exposed128_iid_35": (124,), "exposed128_iid_53": (42, 61)}
ARMS = {"r3": "reference_r3", "e6": "support1_candidate"}

def need(ok, why):
    if not ok:
        raise ValueError(why)

class Accounting:
    def __init__(self, poll):
        self.poll = poll
        self.counts = {}
        self.maxbits = {}
        self.caps = {"saved_fraction_parses": 4352, "full_gamma_rows": 36,
                     "selected_edge_items": 1152, "fraction_arithmetic": 20000,
                     "frozen_conflict_states": 3, "saved_parent_gamma_checks": 12}

    def hit(self, name, amount=1):
        need(type(amount) is int and amount >= 0, "nonnegative count")
        value = self.counts.get(name, 0) + amount
        if name in self.caps:
            need(value <= self.caps[name], "operation cap: " + name)
        self.counts[name] = value

    def bounded(self, value, role):
        need(type(value) is Fraction, "exact rational")
        bits = [abs(value.numerator).bit_length(), value.denominator.bit_length()]
        need(value.denominator > 0 and max(bits) <= 32768, "normalized width cap")
        old = self.maxbits.setdefault(role, [0, 0])
        old[0], old[1] = max(old[0], bits[0]), max(old[1], bits[1])
        return value

    def arithmetic(self, op, a, b):
        self.hit("fraction_arithmetic")
        if op == "add":
            result = a + b
        elif op == "sub":
            result = a - b
        elif op == "mul":
            result = a * b
        elif op == "div":
            need(b != 0, "nonzero divisor")
            result = a / b
        else:
            raise ValueError("unknown arithmetic")
        self.hit("fraction_" + op)
        return self.bounded(result, op)

    def word(self, value, role):
        need(type(value) in (int, float) and math.isfinite(value), "finite F64 word")
        f = float(value)
        need(type(value) is not int or int(f) == value, "exact integer conversion")
        self.hit("raw_F64_fraction_conversions")
        return self.bounded(Fraction(f), role)

def values(obj, case, arm, law, acc):
    need(obj["case_id"] == case["case_id"] and obj["arm"] == ARMS[arm]
         and obj["law"] == law and obj["root"] == case["root"] == 0,
         "saved value identity")
    source = obj["values_exact"]
    need(type(source) is list and len(source) == case["states"], "full value axis")
    result = []
    for text in source:
        if len(result) % 128 == 0:
            acc.poll()
        need(type(text) is str and 0 < len(text) <= 8194, "bounded rational text")
        parts = text.split("/")
        need(len(parts) in (1, 2), "integer or rational")
        for i, part in enumerate(parts):
            digits = part[1:] if i == 0 and part.startswith("-") else part
            need(0 < len(digits) <= 4096 and digits.isascii() and digits.isdecimal(),
                 "bounded decimal digits")
        value = acc.bounded(Fraction(text), "saved_value")
        need(str(value) == text, "canonical saved spelling")
        acc.hit("saved_fraction_parses")
        result.append(value)
    return result

def exact_pair(value):
    return [format(value.numerator, "x"), format(value.denominator, "x")]

def full_gamma(raw, law, state, action, envelope, acc):
    acc.poll()
    acc.hit("full_gamma_rows")
    need(raw["masks"][state][action], "legal full action")
    graph = raw["raw_laws"][law]
    if action in TERMINAL:
        acc.hit("terminal_gamma_rows")
        score = acc.word(graph["terminal_rewards"][state][action], "terminal_reward")
    else:
        row = graph["edges"][state][action - 1]
        need(type(row) is list and 0 < len(row) <= 64, "bounded complete row")
        acc.hit("selected_edge_items", len(row))
        acc.hit("probability_rows_normalized")
        total, score = Fraction(0), Fraction(0)
        words = []
        for item in row:
            need(type(item) is list and len(item) == 3, "mass child fee")
            mass, child, fee = item
            need(type(child) is int and state < child < len(envelope)
                 and raw["states"][child]["tick"] == raw["states"][state]["tick"] + 1,
                 "original strict DAG successor")
            mass = acc.word(mass, "mass")
            fee = acc.word(fee, "fee")
            need(mass >= 0 and fee >= 0, "original nonnegative mass and fee")
            total = acc.arithmetic("add", total, mass)
            words.append((mass, child, fee))
        need(total > 0, "positive original row mass")
        for mass, child, fee in words:
            prob = acc.arithmetic("div", mass, total)
            net = acc.arithmetic("sub", envelope[child], fee)
            score = acc.arithmetic("add", score, acc.arithmetic("mul", prob, net))
    gamma = acc.arithmetic("sub", score, envelope[state])
    return {"law": law, "state": state, "action": action,
            "gamma_hex": exact_pair(gamma), "passes": gamma >= 0,
            "method": "original terminal reward or normalized sum P*(M_child-fee), minus M_state"}

def evaluate_world(raw, case, a0, a1, value_objects, lazy_rows, acc):
    name, n = case["case_id"], case["states"]
    need(name in FIXED and n == {"exposed128_iid_35": 572, "exposed128_iid_53": 516}[name],
         "exact two original conflict worlds")
    need(raw["root"] == case["root"] == 0 and raw["public"]["id"] == case["public_id"],
         "same original root and world")
    need(len(raw["states"]) == len(raw["masks"]) == len(a0) == len(a1)
         == len(lazy_rows) == n and type(a0) is bytes and type(a1) is bytes,
         "complete original axes")
    need(set(raw["raw_laws"]) == set(LAWS), "same two fixed laws")
    need(type(lazy_rows) is list and all(type(row) is list and len(row) == 9
         and type(row[0]) is int and row[0] == i
         and type(row[6]) is int and row[6] in (1, 2, 3, 4)
         for i, row in enumerate(lazy_rows)), "whole saved row schema before indexing")
    observed = tuple(i for i, row in enumerate(lazy_rows) if row[6] == 4)
    need(observed == FIXED[name], "all and only original three conflicts")
    envelopes = {}
    old_values = {}
    for law in LAWS:
        v0 = values(value_objects["r3"][law], case, "r3", law, acc)
        v1 = values(value_objects["e6"][law], case, "e6", law, acc)
        envelopes[law] = [max(x, y) for x, y in zip(v0, v1)]
        acc.hit("envelope_max_comparisons", n)
        old_values[law] = (v0, v1)
    outputs = []
    for i in FIXED[name]:
        acc.hit("frozen_conflict_states")
        row, mask = lazy_rows[i], raw["masks"][i]
        need(type(row) is list and len(row) == 9 and row[:3] == [i, a0[i], a1[i]]
             and row[5:7] == [255, 4] and a0[i] != a1[i], "original complete conflict row")
        need(type(mask) is list and len(mask) == 6 and all(type(x) is bool for x in mask)
             and mask[a0[i]] and mask[a1[i]], "whole original legal mask")
        need(type(raw["states"][i]["tick"]) is int and 0 <= raw["states"][i]["tick"] <= 6,
             "original clock")
        by_law = {}
        for li, law in enumerate(LAWS):
            v0, v1 = old_values[law]
            need(row[3 + li] == ((v1[i] > v0[i]) - (v1[i] < v0[i])),
                 "saved delta sign bound to original values")
            acc.hit("saved_delta_sign_checks")
            results = [full_gamma(raw, law, i, a, envelopes[law], acc)
                       for a in range(6) if mask[a]]
            by_law[law] = {x["action"]: x for x in results}
            for parent, action in enumerate((a0[i], a1[i])):
                old = row[7 + parent][li]
                current = by_law[law][action]
                need(type(old) is list and len(old) == 3 and old[0] in (2, 3, 4),
                     "original requested parent branch")
                if old[0] == 4:
                    need(old[2] == current["gamma_hex"] and old[1] == current["passes"],
                         "full residual equals previously calculated parent Gamma")
                else:
                    need(old[2] is None and old[1] is True and current["passes"],
                         "automatic old proof receives its first numerical residual here")
                    need((old[0] == 2 and parent == 1 and row[3 + li] >= 0)
                         or (old[0] == 3 and parent == 0 and row[3 + li] <= 0),
                         "saved automatic branch matches parent and delta sign")
                acc.hit("saved_parent_gamma_checks")
        admitted = [a for a in range(6) if mask[a]
                    and all(by_law[law][a]["passes"] for law in LAWS)]
        preference = list(dict.fromkeys([a1[i], a0[i]] + list(range(6))))
        selected = next((a for a in preference if a in admitted), 255)
        outputs.append({"case_id": name, "state": i, "a0": a0[i], "a1": a1[i],
                        "legal_mask": mask, "all_legal_residuals": by_law,
                        "admitted_actions": admitted, "selected_action_or_255": selected,
                        "source_conflict_row": row})
    return {"case_id": name, "conflicts": outputs,
            "all_local_conflicts_resolved": all(x["selected_action_or_255"] != 255 for x in outputs),
            "new_policy_value_DP": 0, "new_Actor_calls": 0, "new_training": 0,
            "shared_weight_realization": False}
