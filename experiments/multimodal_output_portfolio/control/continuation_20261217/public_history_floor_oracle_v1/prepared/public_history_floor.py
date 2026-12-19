"""Finite public-history count-policy relaxation; no model or authority.
Partition: E[exp(-(1 + terminal Q32 net reward))], eta=1.
"""
import hashlib
import itertools
import json
import re
import time
from fractions import Fraction
import empirical_entropic_interval as interval

MAX_INPUT = 4 * 1024**2
MAX_OUTPUT = 1024**2
MAX_NODES = 1024
MAX_GROUPS = 128
MAX_BITS = 4096
MAX_WORK = 2_000_000
MAX_POLICIES = 4096
INTERVAL_GIT = "e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40"


class Invalid(ValueError):
    pass


class Exhausted(RuntimeError):
    pass


def need(ok, message):
    if not ok:
        raise Invalid(message)


class Budget:
    def __init__(self, seconds=45, max_work=MAX_WORK):
        need(type(seconds) is int and 1 <= seconds <= 45, "seconds domain")
        need(type(max_work) is int and 0 <= max_work <= MAX_WORK, "work domain")
        self.deadline = time.monotonic() + seconds
        self.limit, self.work = max_work, 0

    def tick(self, amount=1):
        if time.monotonic() >= self.deadline or self.work + amount > self.limit:
            raise Exhausted("shared wall or arithmetic-work limit")
        self.work += amount

    def keep(self, value):
        if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
            raise Exhausted("rational bit limit")
        return value

    def add(self, a, b):
        self.tick()
        return self.keep(a + b)

    def multiply(self, a, b):
        self.tick()
        return self.keep(a * b)


def keys(value, expected):
    need(type(value) is dict and set(value) == set(expected.split()), "exact object keys")


def integer(value, lo, hi):
    need(type(value) is int and lo <= value <= hi, "integer domain")
    return value


def rational(value):
    need(type(value) is list and len(value) == 2, "rational pair")
    for token in value:
        need(type(token) is str and len(token) <= 40 and
             re.fullmatch(r"0|-?[1-9][0-9]*", token) is not None, "decimal rational")
    n, d = map(int, value)
    need(d > 0, "positive rational denominator")
    if max(abs(n).bit_length(), d.bit_length()) > 128:
        raise Exhausted("input rational bit capacity")
    q = Fraction(n, d)
    need([str(q.numerator), str(q.denominator)] == value, "reduced canonical rational")
    return q


def pair(q):
    return [str(q.numerator), str(q.denominator)]


def hex_bytes(value, maximum, empty=True):
    need(type(value) is str, "byte hexadecimal type")
    if len(value) > 2 * maximum:
        raise Exhausted("public byte history capacity")
    need(len(value) % 2 == 0 and (empty or value != "") and
         re.fullmatch(r"[0-9a-f]*", value) is not None, "canonical byte hexadecimal")
    return value


def unique_object(items):
    result = {}
    for key, value in items:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def reject_number(_):
    raise Invalid("floating/nonfinite JSON number is forbidden")


def small_integer(token):
    need(len(token) <= 12, "JSON integer token length")
    return int(token)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def probability_sum(values, budget):
    total = Fraction(0)
    for value in values:
        need(0 < value <= 1, "positive probability")
        total = budget.add(total, value)
    need(total == 1, "probabilities sum exactly one")


def legal_counts(actions, budget):
    result = []

    def extend(left, count, prefix):
        budget.tick()
        if count == 1:
            row = [0] * 5
            for a, n in zip(actions, prefix + [left]):
                row[a] = n
            result.append(tuple(row))
            return
        for n in range(1, left - count + 2):
            extend(left - n, count - 1, prefix + [n])
    extend(16, len(actions), [])
    return result


def compile_input(raw, budget):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_INPUT, "bounded input bytes")
    budget.tick()
    data = json.loads(raw, object_pairs_hook=unique_object, parse_int=small_integer,
                      parse_float=reject_number, parse_constant=reject_number)
    keys(data, "schema binding eta horizon floor_scope floor roots nodes")
    need(data["schema"] == "hepta.public-history-floor-input.v1", "input schema")
    keys(data["binding"], "kind query_sha256 generator_sha256 objective_sha256 history_contract_sha256")
    need(data["binding"]["kind"] in ("analytic_fixture", "fixed_generator_trace"), "input kind")
    for key, value in data["binding"].items():
        if key != "kind":
            need(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None, "binding SHA")
    need(rational(data["eta"]) == 1, "fixed eta=1")
    horizon = integer(data["horizon"], 1, 2)
    need(data["floor_scope"] in ("fixed_initial", "population"), "floor scope")
    need(type(data["floor"]) is list and len(data["floor"]) == 4, "four quality floors")
    floor = tuple(rational(v) for v in data["floor"])
    need(all(0 <= v <= 1 for v in floor), "quality floor domain")
    roots, nodes = data["roots"], data["nodes"]
    need(type(roots) is list and roots and type(nodes) is list and nodes, "nonempty roots/nodes")
    if len(roots) > 16 or len(nodes) > MAX_NODES:
        raise Exhausted("root/node capacity")
    parsed_roots, initial_keys = [], set()
    for root in roots:
        keys(root, "node public_initial_hex weight")
        node = integer(root["node"], 0, len(nodes) - 1)
        initial = hex_bytes(root["public_initial_hex"], 4096, False)
        weight = rational(root["weight"])
        parsed_roots.append((node, initial, weight))
        initial_keys.add(initial)
    probability_sum([r[2] for r in parsed_roots], budget)
    need(data["floor_scope"] != "fixed_initial" or len(initial_keys) == 1,
         "fixed initial means one public state, not one hidden record")
    compiled, groups, group_index, seen, public_types, order = {}, [], {}, set(), {}, []

    def visit(node_id, history, depth, inherited_requested=None):
        budget.tick()
        need(node_id not in seen, "latent forest has no cycles/shared nodes")
        seen.add(node_id)
        node = nodes[node_id]
        need(type(node) is dict and node.get("kind") in ("decision", "terminal"), "node kind")
        kind = node["kind"]
        need(public_types.setdefault(history, kind) == kind, "one public history cannot hide termination")
        if kind == "terminal":
            keys(node, "kind status reward_q32_raw qualities")
            status = node["status"]
            need(status in ("complete", "horizon_failure", "budget_failure"), "terminal status")
            reward = integer(node["reward_q32_raw"], -(1 << 32), 1 << 32)
            need(status == "complete" or reward == -(1 << 32), "fixed failure net reward")
            need(status != "horizon_failure" or depth == horizon, "horizon failure depth")
            need(type(node["qualities"]) is list and len(node["qualities"]) == 4, "terminal qualities")
            qualities = tuple(rational(q) for q in node["qualities"])
            need(all(0 <= q <= 1 for q in qualities), "terminal quality domain")
            compiled[node_id] = {"kind": kind, "reward": reward, "q": qualities, "failure": status != "complete"}
        else:
            keys(node, "kind requested complete branches")
            need(depth < horizon, "decision beyond horizon")
            requested, complete = node["requested"], node["complete"]
            need(all(type(v) is list and len(v) == 4 and all(type(x) is bool for x in v)
                     for v in (requested, complete)), "four boolean masks")
            need(any(requested) and (inherited_requested is None or tuple(requested) == inherited_requested),
                 "fixed nonempty requested mask")
            actions = tuple(i for i in range(4) if requested[i])
            if all(not requested[i] or complete[i] for i in range(4)):
                actions += (4,)
            descriptor = (tuple(requested), tuple(complete), horizon - depth, actions)
            if history not in group_index:
                if len(groups) >= MAX_GROUPS:
                    raise Exhausted("public group capacity")
                group_index[history] = len(groups)
                groups.append({"descriptor": descriptor, "sha256": hashlib.sha256(canonical(history)).hexdigest()})
            group = group_index[history]
            need(groups[group]["descriptor"] == descriptor, "same history needs the same legal menu/state")
            branches = node["branches"]
            need(type(branches) is list and len(branches) == len(actions), "complete legal action branches")
            compiled_branches = []
            for action, branch in zip(actions, branches):
                budget.tick()
                keys(branch, "action outcomes")
                need(type(branch["action"]) is int and branch["action"] == action, "sorted exact legal action set")
                outcomes = branch["outcomes"]
                need(type(outcomes) is list and outcomes, "nonempty chance outcomes")
                if len(outcomes) > 16:
                    raise Exhausted("chance branch capacity")
                parsed = []
                for outcome in outcomes:
                    keys(outcome, "probability observation_hex next")
                    probability = rational(outcome["probability"])
                    observation = hex_bytes(outcome["observation_hex"], 32768)
                    child = integer(outcome["next"], 0, len(nodes) - 1)
                    visit(child, history + ((action, observation),), depth + 1, tuple(requested))
                    need(action != 4 or (nodes[child]["kind"] == "terminal" and nodes[child]["status"] == "complete"),
                         "STOP terminates with declared completion")
                    parsed.append((probability, child))
                probability_sum([v[0] for v in parsed], budget)
                compiled_branches.append((action, tuple(parsed)))
            compiled[node_id] = {"kind": kind, "group": group, "branches": compiled_branches}
        order.append(node_id)

    for node, initial, _ in parsed_roots:
        visit(node, (initial,), 0)
    need(len(seen) == len(nodes), "no omitted/unreachable latent node")
    budget.tick(0)
    return data, floor, parsed_roots, compiled, groups, order


def mixture(rows, budget):
    total = [Fraction(0)] * 7
    for probability, values in rows:
        for j in range(7):
            total[j] = budget.add(total[j], budget.multiply(probability, values[j]))
    return tuple(total)


def evaluate(policy, roots, nodes, order, terminal_values, budget):
    values = {}
    for node_id in order:
        budget.tick()
        node = nodes[node_id]
        if node["kind"] == "terminal":
            values[node_id] = terminal_values[node_id]
            continue
        rows = []
        for action, outcomes in node["branches"]:
            chance = mixture(((probability, values[child]) for probability, child in outcomes), budget)
            rows.append((Fraction(policy[node["group"]][action], 16), chance))
        values[node_id] = mixture(rows, budget)
    result = mixture(((weight, values[node]) for node, _, weight in roots), budget)
    budget.tick(0)
    return result


def solve(raw, budget, policy_cap=MAX_POLICIES):
    report = {"schema": "hepta.public-history-floor-result.v1", "status": "unknown_resource",
              "input_sha256": None, "input_validated": False, "input_provenance_verified": False,
              "deployment_authority": False, "shared_parameter_optimum_claimed": False,
              "approximate_pruning": False, "interval_dependency_git": INTERVAL_GIT}
    need(type(budget) is Budget, "one shared Budget")
    start_work = budget.work
    complete, checked, feasible, best, best_values, lower_min = False, 0, 0, None, None, None
    total_policies, groups, table, data = None, [], [], None
    work = {"exp_terms": 0, "exp_squares": 0, "log_terms": 0}
    try:
        integer(policy_cap, 1, MAX_POLICIES)
        need(type(raw) is bytes and raw, "nonempty input bytes")
        if len(raw) > MAX_INPUT:
            raise Exhausted("input byte capacity")
        report["input_sha256"] = hashlib.sha256(raw).hexdigest()
        data, floor, roots, nodes, groups, order = compile_input(raw, budget)
        report.update(input_validated=True, binding=data["binding"], floor_scope=data["floor_scope"],
                      quality_floor=data["floor"], latent_node_count=len(nodes), public_group_count=len(groups))
        menus = {}
        for group in groups:
            actions = group["descriptor"][3]
            if actions not in menus:
                menus[actions] = legal_counts(actions, budget)
            table.append(menus[actions])
        total_policies = 1
        for choices in table:
            total_policies *= len(choices)
        exp_cache, terminals = {}, {}
        for node_id, node in nodes.items():
            if node["kind"] != "terminal":
                continue
            reward = node["reward"]
            if reward not in exp_cache:
                budget.tick(interval.EXP_DEGREE + 6)
                lo, hi = interval.exp_negative(Fraction(1) + Fraction(reward, 1 << 32), work)
                exp_cache[reward] = Fraction(lo, interval.GRID), Fraction(hi, interval.GRID)
                budget.tick(0)
            terminals[node_id] = node["q"] + exp_cache[reward] + (Fraction(int(node["failure"])),)
        for policy in itertools.product(*table):
            if checked >= policy_cap:
                raise Exhausted("complete-policy enumeration cap")
            values = evaluate(policy, roots, nodes, order, terminals, budget)
            checked += 1
            if not all(values[i] >= floor[i] for i in range(4)):
                continue
            feasible += 1
            lower_min = values[4] if lower_min is None else min(lower_min, values[4])
            if best_values is None or values[5] < best_values[5]:
                witness = [{"public_group": i, "history_sha256": groups[i]["sha256"],
                            "counts": list(row)} for i, row in enumerate(policy)]
                best, best_values = witness, values
        complete = True
        report["status"] = "complete" if feasible else "infeasible_exact"
    except Exhausted as exc:
        report.update(status="unknown_resource", error=str(exc))
    except (Invalid, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        report.update(status="rejected_input", error=str(exc)[:512])
    except interval.Rejected as exc:
        report.update(status="unknown_numerical", error=str(exc)[:512])

    report.update(enumeration_complete=complete, policies_checked=checked, feasible_checked=feasible,
                  public_policy_count_total=None if total_policies is None else str(total_policies),
                  feasibility=("feasible" if best is not None else ("infeasible" if complete else "unknown")),
                  selected_public_policy=best, selected_quality=None, selected_failure_probability=None,
                  selected_partition=None, optimal_partition=None, optimal_ce=None,
                  selected_ce_regret_upper=None, ce_transform_unavailable=None)
    if best_values is not None:
        optimal_lo = lower_min if complete else Fraction(1, 16)
        optimal_hi = best_values[5]
        report.update(selected_quality=[pair(x) for x in best_values[:4]],
                      selected_failure_probability=pair(best_values[6]),
                      selected_partition=[pair(best_values[4]), pair(best_values[5])],
                      optimal_partition=[pair(optimal_lo), pair(optimal_hi)])
        try:
            budget.tick(3 * interval.LOG_TERMS)
            log_two = interval.log_unit(Fraction(2), work)
            log_lo = interval.log_positive(optimal_lo, log_two, work)
            log_hi = interval.log_positive(optimal_hi, log_two, work)
            ce_lo = max(Fraction(-1), -1 - Fraction(log_hi[1], interval.GRID))
            ce_hi = min(Fraction(1), -1 - Fraction(log_lo[0], interval.GRID))
            need(ce_lo <= ce_hi, "CE interval order")
            budget.tick(0)
            report["optimal_ce"] = [pair(ce_lo), pair(ce_hi)]
            report["selected_ce_regret_upper"] = pair(ce_hi - ce_lo)
        except (Exhausted, interval.Rejected, Invalid) as exc:
            report["ce_transform_unavailable"] = str(exc)[:512]
    report.update(arithmetic_work={"start": start_work, "end": budget.work,
                                  "delta": budget.work - start_work, "shared_limit": budget.limit},
                  transcendental_work=work,
                  limits={"input_bytes": MAX_INPUT, "output_bytes": MAX_OUTPUT, "nodes": MAX_NODES,
                          "groups": MAX_GROUPS, "rational_bits": MAX_BITS, "policy_cap": policy_cap},
                  reward_scope="declared terminal net Q32, including fixed -1 failure; no added fee",
                  optimality_scope="fixed generator and one count distribution per complete public history")
    need(len(canonical(report)) <= MAX_OUTPUT, "output byte limit")
    return report
