"""Frozen bank-coordinate interventions and independent mechanism checks."""
from fractions import Fraction
import hashlib
import math
import struct
import numpy as np

ARMS = ("original_belief", "bank83_all_nodes", "bank83_reversed_all_nodes",
        "bank83_one_old_occupied_node")
TERMINAL = (0, 4, 5)


def charge(work, name, amount=1):
    work[name] = work.get(name, 0) + amount


def array_hash(value):
    return hashlib.sha256(np.ascontiguousarray(value, dtype="<f8").tobytes()).hexdigest()


def actions(scores, masks):
    return np.where(masks, scores, -np.inf).argmax(1)


def replay_check(x, rebuilt, cached, posterior, protocol):
    n = len(cached)
    if (x.shape != (n, 85) or rebuilt.shape != (n, 49) or cached.shape != (n, 49)
            or np.shape(posterior) != (n,)
            or not all(np.isfinite(v).all() for v in (x, rebuilt, cached, posterior))
            or not np.array_equal(rebuilt[:, 48], np.ones(n))
            or not np.array_equal(cached[:, 48], np.ones(n))):
        raise ValueError("INPUT_REPLAY_MISMATCH: complete finite X/H profile")
    bank = x[:, 83].copy()
    if np.any(bank < 0) or np.any(bank > 1):
        raise ValueError("INPUT_REPLAY_MISMATCH: bank outside probability domain; no clipping")
    h_error = float(np.max(np.abs(rebuilt - cached)))
    p_error = float(np.max(np.abs(bank - posterior)))
    record = dict(X_sha256=array_hash(x), reconstructed_H_sha256=array_hash(rebuilt),
        cached_H_sha256=array_hash(cached), bank_sha256=array_hash(bank),
        hidden_max_abs_error=h_error, bank_posterior_max_abs_error=p_error,
        hidden_bitwise_equal=rebuilt.tobytes() == cached.tobytes(),
        bank_posterior_bitwise_equal=bank.tobytes() == np.asarray(posterior).tobytes(),
        near_half_sign_disagreements=int(np.count_nonzero(
            np.sign(bank - .5) != np.sign(np.asarray(posterior) - .5))))
    if (h_error > protocol["hidden_cache_max_abs_tolerance"]
            or p_error > protocol["bank_graph_posterior_max_abs_tolerance"]):
        raise ValueError("INPUT_REPLAY_MISMATCH: " + repr(record))
    return bank, record


def interventions(original, bank, masks):
    n = len(bank)
    if (original.shape != (n, 6) or masks.shape != (n, 6)
            or not masks[:, [0, 4, 5]].all()
            or not np.isfinite(original).all() or not np.isfinite(bank).all()
            or np.any(bank < 0) or np.any(bank > 1) or np.any(original[:, 0] != 0)):
        raise ValueError("complete symmetric-terminal score profile required")
    correct = original.copy()
    correct[:, 4], correct[:, 5] = 1 - 2 * bank, 2 * bank - 1
    reverse = correct.copy()
    reverse[:, [4, 5]] = correct[:, [5, 4]]
    for value in (correct, reverse):
        if value[:, :4].tobytes() != original[:, :4].tobytes():
            raise ArithmeticError("intervention changed STOP/Q")
    left, right = actions(correct, masks), actions(reverse, masks)
    continuation_or_stop = (left < 4) | (right < 4)
    if (not np.array_equal(left[continuation_or_stop], right[continuation_or_stop])
            or np.any(left[~continuation_or_stop] + right[~continuation_or_stop] != 9)):
        raise ArithmeticError("terminal swap changed continuation/tie decision")
    return dict(zip(ARMS[:3], (original.copy(), correct, reverse)))


def choose_node(worlds, work, budget):
    selected = None
    for world_index, world in enumerate(worlds):
        graph, detail = world["graph"], world["old_detail"]
        bank_actions = actions(world["scores"][ARMS[1]], world["masks"])
        for node, new in enumerate(bank_actions):
            if node % 128 == 0:
                budget()
            charge(work, "single_node_selection_rows")
            d = float(detail["occupancy"][node])
            if d <= 0 or int(new) == int(detail["actions"][node]):
                continue
            if int(new) in TERMINAL:
                q = float(graph["terminal"][node][int(new)])
            else:
                q = 0.
                for probability, after, fee in graph["edges"][node][int(new) - 1]:
                    q += probability * (float(detail["values"][after]) - fee)
                    charge(work, "single_node_selection_edges")
            advantage = q - float(detail["values"][node])
            effect = d * advantage
            if not math.isfinite(effect):
                raise ArithmeticError("nonfinite old-policy local effect")
            key = (-abs(effect), -d, world["world_index"], node)
            if selected is None or key < selected["key"]:
                selected = dict(key=key, world=world_index, world_index=world["world_index"],
                    node=node, old_action=int(detail["actions"][node]), bank_action=int(new),
                    old_occupancy=d, old_advantage=advantage, old_local_effect=effect)
    return selected


def swap_check(graph, bank, reverse):
    br, bd = bank
    rr, rd = reverse
    if (bd["occupancy"].tobytes() != rd["occupancy"].tobytes()
            or struct.pack(">d", br["expected_expense"]) != struct.pack(">d", rr["expected_expense"])):
        raise ArithmeticError("bank/reverse occupancy or fees differ")
    terminal = np.asarray(graph["terminal"])
    if not np.array_equal(terminal[:, 4], -terminal[:, 5]):
        raise ArithmeticError("actual terminal payoff is not antisymmetric")
    difference = br["utility"] - rr["utility"]
    expected = 2 * br["expected_terminal_reward"]
    tolerance = br["PDI_tolerance"] + rr["PDI_tolerance"] + 8 * np.finfo(float).eps * (
        1 + abs(br["utility"]) + abs(rr["utility"]) + abs(expected))
    residual = difference - expected
    if abs(residual) > tolerance:
        raise ArithmeticError("bank/reverse reward identity failed")
    return dict(occupancy_bitwise_equal=True, expected_expense_bitwise_equal=True,
        utility_difference=difference, twice_bank_terminal_reward=expected,
        identity_residual=residual, propagated_original_tolerance=tolerance)


def exact_single(exact, graph, old_actions, candidate_actions, node, work, budget):
    if [i for i, (a, b) in enumerate(zip(old_actions, candidate_actions)) if a != b] != [node]:
        raise ValueError("single-node action binding differs")
    charge(work, "exact_certificate_calls")
    certificate = exact.certify(graph, old_actions, candidate_actions)
    charge(work, "exact_policy_DPs", 2)
    charge(work, "exact_occupancy_passes")
    charge(work, "exact_graph_validation_calls")
    n, order, initial, _, terminal, edges, _, _ = exact.validate(graph, old_actions, candidate_actions)
    values, occupancy = [Fraction(0) for _ in range(n)], [Fraction(0) for _ in range(n)]
    charge(work, "exact_witness_old_dp_started")
    for j in reversed(order):
        budget()
        charge(work, "exact_witness_old_dp_rows")
        a = old_actions[j]
        values[j] = terminal[j][a] if a in TERMINAL else sum(
            (p * (values[k] - fee) for p, k, fee in edges[j][a - 1]), Fraction(0))
    charge(work, "exact_policy_DPs")
    occupancy[initial] = Fraction(1)
    charge(work, "exact_witness_old_occupancy_started")
    for j in order:
        budget()
        charge(work, "exact_witness_old_occupancy_rows")
        a = old_actions[j]
        if a not in TERMINAL:
            for p, k, _ in edges[j][a - 1]:
                occupancy[k] += occupancy[j] * p
    charge(work, "exact_occupancy_passes")
    a = candidate_actions[node]
    q = terminal[node][a] if a in TERMINAL else sum(
        (p * (values[k] - fee) for p, k, fee in edges[node][a - 1]), Fraction(0))
    advantage = q - values[node]
    gain = occupancy[node] * advantage
    observed = Fraction(int(certificate["initial_delta"]["numerator"]),
                        int(certificate["initial_delta"]["denominator"]))
    if observed != gain:
        raise ArithmeticError("exact old-occupancy single-node identity failed")
    return dict(certificate=certificate, old_occupancy=exact.pair(occupancy[node]),
        old_advantage=exact.pair(advantage), exact_local_effect=exact.pair(gain),
        exact_old_occupancy_identity=True)


def summary(changes, original):
    return dict(mean_utility_delta=float(np.mean(changes)), worst_world_delta=min(changes),
        original_generation_quality_gate=(
            float(np.mean(changes)) > original["mean_improvement_threshold"]
            and min(changes) >= -original["maximum_selection_world_loss"]),
        no_adoption=True)


def pdi_breakdown(graph, old_report, old, report, candidate, work, budget):
    groups = {}
    total = 0.
    for node, new in enumerate(candidate["actions"]):
        if node % 128 == 0:
            budget()
        charge(work, "old_policy_pdi_rows")
        previous, new = int(old["actions"][node]), int(new)
        if new in TERMINAL:
            q = float(graph["terminal"][node][new])
        else:
            q = 0.
            for probability, after, fee in graph["edges"][node][new - 1]:
                q += probability * (float(old["values"][after]) - fee)
                charge(work, "old_policy_pdi_edges")
        contribution = float(candidate["occupancy"][node]) * (q - float(old["values"][node]))
        if previous == new:
            group = "unchanged"
        elif previous not in TERMINAL and new in TERMINAL:
            group = "continue_to_terminal"
        elif previous in TERMINAL and new not in TERMINAL:
            group = "terminal_to_continue"
        elif previous in (4, 5) and new in (4, 5):
            group = "terminal_direction_flip"
        elif previous in TERMINAL:
            group = "terminal_other_change"
        else:
            group = "continue_to_continue"
        row = groups.setdefault(group, dict(nodes=0, old_reached=0, candidate_reached=0,
                                           occupied_advantage=0.))
        row["nodes"] += 1
        row["old_reached"] += int(old["occupancy"][node] > 0)
        row["candidate_reached"] += int(candidate["occupancy"][node] > 0)
        row["occupied_advantage"] += contribution
        total += contribution
    difference = report["utility"] - old_report["utility"]
    tolerance = report["PDI_tolerance"] + old_report["PDI_tolerance"] + 8 * np.finfo(float).eps * (
        1 + abs(difference) + abs(total))
    if abs(difference - total) > tolerance:
        raise ArithmeticError("candidate-occupancy old-policy PDI decomposition failed")
    return dict(groups=groups, candidate_occupancy_advantage_sum=total,
        delta_minus_sum=difference - total, propagated_original_tolerance=tolerance,
        expense_delta=report["expected_expense"] - old_report["expected_expense"],
        terminal_reward_delta=report["expected_terminal_reward"] - old_report["expected_terminal_reward"],
        newly_reached_nodes=int(np.count_nonzero((old["occupancy"] == 0) & (candidate["occupancy"] > 0))),
        fees_already_in_advantage=True)
