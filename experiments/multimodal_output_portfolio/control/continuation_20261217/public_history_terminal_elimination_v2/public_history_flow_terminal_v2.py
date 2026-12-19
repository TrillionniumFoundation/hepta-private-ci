"""V2 exact elimination of nonroot terminal flows; the input forest is unchanged."""
import hashlib
from fractions import Fraction as F
import public_history_floor as original
import empirical_entropic_interval as interval
import bounded_rational_lp as lp

CORE_GIT = "35475f747f53b325c85425244e430ba74952095a"
INTERVAL_GIT = "e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40"
PROOF_GIT = "4ef0d8b8fd43e93c0803b8e4fe1d1bb6729f2717"


def _row(mapping, rhs=F(0)):
    return tuple(sorted((j, value) for j, value in mapping.items() if value)), rhs


def matrix_data(matrix):
    return {"variables": matrix.n,
            "equal": [[[j, original.pair(c)] for j, c in row] + [["rhs", original.pair(b)]]
                      for row, b in matrix.equal],
            "greater": [[[j, original.pair(c)] for j, c in row] + [["rhs", original.pair(b)]]
                        for row, b in matrix.greater],
            "lower": [original.pair(x) for x in matrix.lower],
            "upper": [original.pair(x) for x in matrix.upper]}


def build(raw, parsed, ops, transcendental_work):
    """parsed must be the complete return of original.compile_input(raw, shared_budget).
    Raw histories, never just their hashes, are the internal equivalence keys.
    """
    data, floor, roots, nodes, groups, order = parsed
    buckets, reference, node_history = {}, {}, {}

    def visit(node_id, history, weight):
        ops.tick()
        buckets.setdefault(history, []).append((node_id, weight))
        reference[history] = ops.add(reference.get(history, F(0)), weight)
        node_history[node_id] = history
        if nodes[node_id]["kind"] == "decision":
            for (action, outcomes), public_branch in zip(
                    nodes[node_id]["branches"], data["nodes"][node_id]["branches"]):
                for (chance, child), observed in zip(outcomes, public_branch["outcomes"]):
                    visit(child, history + ((action, observed["observation_hex"]),),
                          ops.mul(weight, chance))
    for node, initial, weight in roots:
        visit(node, (initial,), weight)
    histories = tuple(sorted(buckets, key=original.canonical))
    retained = tuple(h for h in histories if len(h) == 1 or
                     nodes[buckets[h][0][0]]["kind"] == "decision")
    x_index = {h: i for i, h in enumerate(retained)}
    group_history, u_index, next_index = {}, {}, len(retained)
    for h in histories:
        node = nodes[buckets[h][0][0]]
        if node["kind"] == "decision":
            group = node["group"]
            original.need(all(nodes[n]["group"] == group for n, _ in buckets[h]),
                          "original public policy group matches raw history")
            group_history[group] = h
            for action in groups[group]["descriptor"][3]:
                u_index[h, action] = next_index
                next_index += 1
    expected_rows = len(retained) + len(group_history) + len(u_index) + 4
    if next_index > lp.MAX_VARIABLES or expected_rows > lp.MAX_ROWS:
        raise original.Exhausted("public flow exceeds declared small LP domain")
    original.need(len(group_history) == len(groups), "all original groups retained")
    lower, upper = [F(0)] * next_index, [F(0)] * next_index
    exp_cache, terminals = {}, {}
    for node_id, node in nodes.items():
        ops.tick()
        if node["kind"] != "terminal":
            continue
        reward = node["reward"]
        if reward not in exp_cache:
            ops.tick(interval.EXP_DEGREE + 6)
            lo, hi = interval.exp_negative(F(1) + F(reward, 1 << 32), transcendental_work)
            exp_cache[reward] = (F(lo, interval.GRID), F(hi, interval.GRID))
            ops.tick(0)
        terminals[node_id] = node["q"] + exp_cache[reward] + (F(int(node["failure"])),)
    collapsed, transition, terminal_affine, equal, greater = {}, {}, {}, [], []
    for h in histories:
        d, i = reference[h], x_index.get(h)
        original.need(d > 0, "positive chance-only reference mass")
        if len(h) == 1:
            equal.append(_row({i: F(1)}, d))
        else:
            parent, action = h[:-1], h[-1][0]
            chance = ops.div(d, reference[parent])
            original.need(0 < chance <= 1, "public conditional chance domain")
            transition.setdefault((parent, action), []).append((h, chance))
            if i is not None:
                equal.append(_row({i: F(1), u_index[parent, action]: -chance}))
        node = nodes[buckets[h][0][0]]
        if node["kind"] == "decision":
            actions = groups[node["group"]]["descriptor"][3]
            row = {i: F(-1)}
            for action in actions:
                j = u_index[h, action]
                row[j] = F(1)
                greater.append(_row({j: F(16), i: F(-1)}))
            equal.append(_row(row))
        else:
            values = tuple(ops.div(ops.total(ops.mul(weight, terminals[n][k])
                           for n, weight in buckets[h]), d) for k in range(7))
            collapsed[h] = values
            j, factor = ((i, F(1)) if i is not None else
                         (u_index[h[:-1], h[-1][0]], chance))
            terminal_affine[h] = (j, factor)
            lower[j] = ops.add(lower[j], ops.mul(factor, values[4]))
            upper[j] = ops.add(upper[j], ops.mul(factor, values[5]))
    original.need(ops.total(reference[h] for h in histories if len(h) == 1) == 1,
                  "initial mixture normalized within declared floor scope")
    for h, action in u_index:
        original.need(ops.total(prob for _, prob in transition[h, action]) == 1,
                      "every action keeps its full public chance law")
    for k in range(4):
        coefficients = {}
        for h, values in collapsed.items():
            j, factor = terminal_affine[h]
            coefficients[j] = ops.add(coefficients.get(j, F(0)), ops.mul(factor, values[k]))
        greater.append(_row(coefficients, floor[k]))
    matrix = lp.Matrix(next_index, tuple(equal), tuple(greater), tuple(lower), tuple(upper))
    dimensions = lp.check_matrix(matrix, ops)
    matrix_sha = hashlib.sha256(original.canonical(matrix_data(matrix))).hexdigest()
    return {"raw_sha256": hashlib.sha256(raw).hexdigest(), "data": data, "floor": floor,
            "roots": roots, "nodes": nodes, "groups": groups, "order": order,
            "histories": histories, "buckets": buckets, "reference": reference,
            "group_history": group_history, "x_index": x_index, "u_index": u_index,
            "transition": transition, "terminal_values": terminals, "collapsed": collapsed,
            "retained_histories": retained, "terminal_affine": terminal_affine,
            "matrix": matrix, "matrix_sha256": matrix_sha, "dimensions": dimensions}


def _mix(rows, ops):
    result = [F(0)] * 7
    for probability, values in rows:
        for i in range(7):
            result[i] = ops.add(result[i], ops.mul(probability, values[i]))
    return tuple(result)


def evaluate_probabilities(prepared, policy, ops):
    """Independent recursion on original latent nodes, not the collapsed matrix."""
    original.need(type(policy) is tuple and len(policy) == len(prepared["groups"]),
                  "complete public probability table")
    for group, row in zip(prepared["groups"], policy):
        original.need(type(row) is tuple and len(row) == 5, "five action coordinates")
        actions = group["descriptor"][3]
        for a, value in enumerate(row):
            ops.keep(value)
            original.need(value >= F(1, 16) if a in actions else value == 0,
                          "legal continuous menu floor or zero")
        original.need(ops.total(row) == 1, "one behavioral distribution")
    values = {}
    for node_id in prepared["order"]:
        ops.tick()
        node = prepared["nodes"][node_id]
        if node["kind"] == "terminal":
            values[node_id] = prepared["terminal_values"][node_id]
        else:
            values[node_id] = _mix(((policy[node["group"]][a],
                _mix(((chance, values[child]) for chance, child in outcomes), ops))
                for a, outcomes in node["branches"]), ops)
    return _mix(((weight, values[node]) for node, _, weight in prepared["roots"]), ops)


def verify_flow(prepared, vector, ops):
    """Verify the reduced matrix, reconstruct every original x, then rewalk latent paths."""
    objective = lp.verify_primal(prepared["matrix"], vector, ops)
    full = {}
    for h in prepared["histories"]:
        if h in prepared["x_index"]:
            mass = vector[prepared["x_index"][h]]
        else:
            chance = ops.div(prepared["reference"][h], prepared["reference"][h[:-1]])
            mass = ops.mul(chance, vector[prepared["u_index"][h[:-1], h[-1][0]]])
        ops.keep(mass)
        original.need(mass >= 0, "reconstructed public mass nonnegative")
        full[h] = mass
    policy = []
    for h in prepared["histories"]:
        if len(h) == 1:
            original.need(full[h] == prepared["reference"][h], "original root flow")
        else:
            chance = ops.div(prepared["reference"][h], prepared["reference"][h[:-1]])
            original.need(full[h] == ops.mul(chance,
                vector[prepared["u_index"][h[:-1], h[-1][0]]]), "original incoming flow")
    for i, group in enumerate(prepared["groups"]):
        h = prepared["group_history"][i]
        mass = full[h]
        original.need(mass > 0, "positive public reach under legal lower bounds")
        row, outgoing = [F(0)] * 5, []
        for a in group["descriptor"][3]:
            action_mass = vector[prepared["u_index"][h, a]]
            original.need(ops.mul(F(16), action_mass) >= mass, "original action lower bound")
            outgoing.append(action_mass)
            row[a] = ops.div(action_mass, mass)
        original.need(ops.total(outgoing) == mass, "original action conservation")
        policy.append(tuple(row))
    policy = tuple(policy)
    reached = {}

    def visit(node_id, history, mass):
        ops.tick()
        reached[history] = ops.add(reached.get(history, F(0)), mass)
        node = prepared["nodes"][node_id]
        if node["kind"] == "decision":
            for (action, outcomes), branch in zip(
                    node["branches"], prepared["data"]["nodes"][node_id]["branches"]):
                for (chance, child), observed in zip(outcomes, branch["outcomes"]):
                    visit(child, history + ((action, observed["observation_hex"]),),
                          ops.mul(ops.mul(mass, policy[node["group"]][action]), chance))
    for node, initial, mass in prepared["roots"]:
        visit(node, (initial,), mass)
    original.need(set(reached) == set(full) and all(reached[h] == full[h] for h in full),
                  "every full public mass independently matches original latent reach")
    latent = evaluate_probabilities(prepared, policy, ops)
    public = tuple(ops.total(ops.mul(full[h], values[k])
                   for h, values in prepared["collapsed"].items()) for k in range(7))
    terminal_mass = ops.total(full[h] for h in prepared["collapsed"])
    original.need(terminal_mass == 1 and latent == public and latent[4:6] == objective,
                  "original latent moments, full terminal flow and reduced objective agree")
    original.need(all(latent[k] >= prepared["floor"][k] for k in range(4)),
                  "same declared conditional or population quality floor")
    return {"policy": policy, "moments": latent,
            "full_public_x": tuple(full[h] for h in prepared["histories"]),
            "full_history_order": "canonical original raw-history order",
            "original_flow_and_latent_reach_verified": True}


def lift_and_verify_dual(prepared, record, ops, farkas=False):
    """Lift terminal equality multipliers; check every uneliminated original column."""
    original.need(type(record) is dict and set(record) == {"v", "lambda", "value"},
                  "exact reduced dual record")
    v, lam = record["v"], record["lambda"]
    ops.keep(record["value"])
    value = lp.verify_dual(prepared["matrix"], v, lam, ops, farkas=farkas)
    original.need(value == record["value"], "reduced dual value binding")
    flow_v, conservation, cursor = {}, {}, 0
    for h in prepared["histories"]:
        if h in prepared["x_index"]:
            flow_v[h] = v[cursor]
            cursor += 1
        node = prepared["nodes"][prepared["buckets"][h][0][0]]
        if node["kind"] == "decision":
            conservation[h] = v[cursor]
            cursor += 1
    original.need(cursor == len(v) and len(lam) == len(prepared["u_index"]) + 4,
                  "exact retained equality and inequality order")
    action_lam = dict(zip(prepared["u_index"], lam[:-4]))
    quality_lam = lam[-4:]
    for h, values in prepared["collapsed"].items():
        if h not in prepared["x_index"]:
            cost = F(0) if farkas else values[4]
            flow_v[h] = ops.add(cost, -ops.total(
                ops.mul(quality_lam[k], values[k]) for k in range(4)))
    for h in prepared["histories"]:
        lhs = flow_v[h]
        if h in conservation:
            lhs = ops.add(lhs, -conservation[h])
            group = prepared["nodes"][prepared["buckets"][h][0][0]]["group"]
            lhs = ops.add(lhs, -ops.total(action_lam[h, a]
                         for a in prepared["groups"][group]["descriptor"][3]))
            cost = F(0)
        else:
            values = prepared["collapsed"][h]
            lhs = ops.add(lhs, ops.total(ops.mul(quality_lam[k], values[k]) for k in range(4)))
            cost = F(0) if farkas else values[4]
        original.need(lhs <= cost, "full original x column dual inequality")
    for h, action in prepared["u_index"]:
        lhs = ops.add(conservation[h], ops.mul(F(16), action_lam[h, action]))
        lhs = ops.add(lhs, -ops.total(ops.mul(chance, flow_v[child])
                     for child, chance in prepared["transition"][h, action]))
        original.need(lhs <= 0, "full original action column dual inequality")
    full_value = ops.total(ops.mul(prepared["reference"][h], flow_v[h])
                          for h in prepared["histories"] if len(h) == 1)
    full_value = ops.add(full_value, ops.total(
        ops.mul(prepared["floor"][k], quality_lam[k]) for k in range(4)))
    original.need(full_value == value and (not farkas or full_value > 0),
                  "full original dual RHS and Farkas sign")
    return {"value": full_value, "flow_multipliers": tuple(flow_v[h] for h in prepared["histories"]),
            "conservation_multipliers": tuple(conservation[prepared["group_history"][i]]
                for i in range(len(prepared["groups"]))), "lambda": lam,
            "full_original_columns_checked": len(prepared["histories"]) + len(prepared["u_index"]),
            "original_matrix_not_a_solver_tableau": True}

def check_counts(prepared, counts, ops):
    original.need(type(counts) in (list, tuple) and len(counts) == len(prepared["groups"]),
                  "complete integer public policy")
    clean = []
    for group, row in zip(prepared["groups"], counts):
        original.need(type(row) in (list, tuple) and len(row) == 5, "five integer counts")
        actions = group["descriptor"][3]
        original.need(all(type(n) is int and (1 <= n <= 16 if a in actions else n == 0)
                          for a, n in enumerate(row)) and sum(row) == 16, "exact count menu")
        clean.append(tuple(row))
    # Reuse the old evaluator unchanged, including every latent failure branch.
    values = original.evaluate(tuple(clean), prepared["roots"], prepared["nodes"],
                               prepared["order"], prepared["terminal_values"], ops.budget)
    for value in values:
        ops.keep(value)
    return {"counts": tuple(clean), "moments": values,
            "feasible": all(values[k] >= prepared["floor"][k] for k in range(4))}


def hamilton(prepared, policy, ops):
    original.need(type(policy) is tuple and len(policy) == len(prepared["groups"]),
                  "Hamilton uses the same complete public policy domain")
    counts, local = [], []
    max_tv = F(0)
    for i, (group, probabilities) in enumerate(zip(prepared["groups"], policy)):
        actions = group["descriptor"][3]
        original.need(len(probabilities) == 5 and ops.total(probabilities) == 1,
                      "Hamilton probability dimensions and sum")
        scaled, fractions, row = {}, {}, [0] * 5
        for a, value in enumerate(probabilities):
            ops.keep(value)
            original.need(value >= F(1, 16) if a in actions else value == 0,
                          "Hamilton legal probability floor")
            if a in actions:
                scaled[a] = ops.mul(F(16), value)
                row[a] = scaled[a].numerator // scaled[a].denominator
                fractions[a] = ops.add(scaled[a], -F(row[a]))
        remainder = 16 - sum(row)
        original.need(0 <= remainder < len(actions) and
                      ops.total(fractions.values()) == remainder, "integer Hamilton remainder")
        chosen = sorted(actions, key=lambda a: (-fractions[a], a))[:remainder]
        for a in chosen:
            row[a] += 1
        original.need(sum(row) == 16 and all(row[a] >= 1 for a in actions),
                      "rounded positive counts")
        tv = ops.div(ops.total(abs(ops.add(probabilities[a], -F(row[a], 16)))
                     for a in range(5)), F(2))
        formula = ops.div(ops.add(F(remainder), -ops.total(fractions[a] for a in chosen)), F(16))
        universal = F((len(actions) ** 2) // 4, 16 * len(actions))
        original.need(tv == formula and 0 <= tv <= universal, "exact Hamilton TV bound")
        max_tv = max(max_tv, tv)
        counts.append(tuple(row))
        local.append({"public_group": i, "history_sha256": group["sha256"],
                      "remainder": remainder, "incremented_actions": chosen,
                      "actual_tv": tv, "menu_tv_bound": universal})
    agreement = F(1)
    for _ in range(prepared["data"]["horizon"]):
        agreement = ops.mul(agreement, ops.add(F(1), -max_tv))
    return {"counts": tuple(counts), "local": local, "maximum_local_tv": max_tv,
            "trajectory_tv_bound": ops.add(F(1), -agreement)}


def public_summary(prepared):
    return {"input_sha256": prepared["raw_sha256"], "binding": prepared["data"]["binding"],
            "floor_scope": prepared["data"]["floor_scope"],
            "floor": prepared["data"]["floor"], "horizon": prepared["data"]["horizon"],
            "latent_nodes": len(prepared["nodes"]),
            "public_nodes": len(prepared["histories"]),
            "public_decision_groups": len(prepared["groups"]),
            "latent_terminal_nodes": len(prepared["terminal_values"]),
            "public_terminal_nodes": len(prepared["collapsed"]),
            "matrix_sha256": prepared["matrix_sha256"], "dimensions": prepared["dimensions"],
            "solver_retained_x": len(prepared["x_index"]),
            "eliminated_nonroot_terminal_x": len(prepared["histories"])-len(prepared["x_index"]),
            "original_full_variables": len(prepared["histories"])+len(prepared["u_index"]),
            "root_terminal_x_retained": sum(len(h) == 1 for h in prepared["collapsed"]),
            "terminal_substitution_is_exact": True,
            "policy_history_keys": [g["sha256"] for g in prepared["groups"]],
            "input_provenance_verified": False, "history_hashes_are_authority": False,
            "behavioral_randomness_independence_is_input_contract": True}
