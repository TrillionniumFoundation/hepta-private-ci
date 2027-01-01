"""Forward support of one saved C policy, never an all-action planner."""
from fractions import Fraction as F
import heapq
import math
import struct

from terminal_box import bounded, exact_sum, need

MAX_PREFIX_NODES = 121
MAX_TERMINAL_HISTORIES = 27


def word(value):
    need(type(value) in (int, float) and math.isfinite(value), "finite numeric word")
    f = float(value)
    need(type(value) is not int or int(f) == value, "exact integer conversion")
    return bounded(F(f))


def word_hex(value):
    word(value)
    return struct.pack("<d", float(value)).hex()


def completed_reads(state):
    b = state["budget"]
    need(type(b) is int and 0 <= b <= 3, "remaining read budget")
    count = 3 - b - int(state["pending"] is not None)
    need(0 <= count <= 3, "completed read count")
    return count


def selected_row(world, graph, index, action):
    """Normalize only the already selected C row, retaining every zero edge."""
    states, masks = world["states"], world["masks"]
    state = states[index]
    need(action in (1, 2, 3) and masks[index][action], "fixed legal continuation")
    need(0 <= state["tick"] < 6 and type(state["tick"]) is int, "predeadline tick")
    raw = graph["edges"][index][action - 1]
    need(len(raw) in (1, 3), "full formal no-completion or failure/0/1 support")
    decoded, structure = [], []
    branch = len(raw) == 3
    before_count = completed_reads(state)
    expected_budget = state["budget"] - int(action == 2)
    for mass, child, fee in raw:
        need(type(child) is int and index < child < len(states), "strict saved DAG")
        after = states[child]
        need(after["tick"] == state["tick"] + 1 and after["budget"] == expected_budget,
             "clock and read-budget transition")
        need(completed_reads(after) == before_count + int(branch), "one branch per completed READ")
        mass, fee_exact = word(mass), word(fee)
        need(mass >= 0 and fee_exact >= 0, "nonnegative probability/fee")
        decoded.append((mass, child, fee_exact))
        structure.append((child, word_hex(fee)))
    total = exact_sum(x[0] for x in decoded)
    need(total > 0, "positive saved row mass")
    edges = [(bounded(m / total), child, fee) for m, child, fee in decoded]
    need(exact_sum(x[0] for x in edges) == 1, "canonical exact row normalization")
    return edges, tuple(structure)


def collect(world, graph, actions, check_budget=None):
    """Return the formal fixed-C terminal cells and law-specific arrivals.

    Calling this is scientific forward enumeration. Merely importing this file
    or preparing source does not call it. No Actor or Bellman max DP exists.
    """
    need(set(world) == {"public", "states", "masks", "root"}, "allowed world fields")
    public = world["public"]
    need(public["schema"] == "joint-current-at-due-fixed-deadline-v1" and
         public["deadline"] == public["target_tick"] == 6 and public["initial_budget"] == 3,
         "fixed public task contract")
    states, masks = world["states"], world["masks"]
    n, root = len(states), world["root"]
    need(root == 0 and n > 0 and len(masks) == len(actions) == n, "saved axes")
    need(len(graph["edges"]) == len(graph["posterior"]) == n, "graph axes")
    need(states[root]["tick"] == 0 and states[root]["budget"] == 3 and
         states[root]["pending"] is None and word(states[root]["charges"]) == 0,
         "fixed task initial state")
    start = (root, F(0))
    masses, histories = {start: F(1)}, {start: 1}
    heap, discovered, visited = [start], {start}, set()
    rows, structures = [], {}
    calls, continuation, task_fees = F(0), F(0), F(0)
    formal_edges, terminal_histories = 0, 0
    fee_residuals = {}
    while heap:
        if check_budget is not None:
            check_budget()
        key = heapq.heappop(heap)
        need(key not in visited, "one topological processing per augmented node")
        visited.add(key)
        need(len(visited) <= MAX_PREFIX_NODES, "fixed-path prefix cap")
        i, fee = key
        mu, paths = masses[key], histories[key]
        action, state = actions[i], states[i]
        need(type(action) is int and 0 <= action < 6 and len(masks[i]) == 6 and
             type(masks[i][action]) is bool and masks[i][action], "saved C action/mask")
        need(type(state["tick"]) is int and 0 <= state["tick"] <= 6, "source horizon")
        calls = bounded(calls + mu)
        if action in (0, 4, 5):
            p = word(graph["posterior"][i])
            need(0 <= p <= 1, "saved nominal/evaluation posterior")
            q = 1 - p if action == 4 else p
            rows.append(dict(key=f"{i}:{fee.numerator}/{fee.denominator}",
                             state_index=i, fee=fee, mass=mu, correct=bounded(q),
                             positive_p=p, can_commit=action in (4, 5),
                             original_action=action, formal_histories=paths,
                             owner_fee_word=word(state["charges"])))
            terminal_histories += paths
            need(terminal_histories <= MAX_TERMINAL_HISTORIES, "terminal-history cap")
            continue
        continuation = bounded(continuation + mu)
        edges, structure = selected_row(world, graph, i, action)
        if i in structures:
            need(structures[i] == structure, "single physical C-row structure")
        structures[i] = structure
        for probability, child, charge in edges:
            formal_edges += 1
            after_key = (child, bounded(fee + charge))
            need(after_key not in visited, "strict forward accounting")
            masses[after_key] = bounded(masses.get(after_key, F(0)) + mu * probability)
            histories[after_key] = histories.get(after_key, 0) + paths
            task_fees = bounded(task_fees + mu * probability * charge)
            if after_key not in discovered:
                discovered.add(after_key)
                need(len(discovered) <= MAX_PREFIX_NODES, "fixed-path discovered cap")
                heapq.heappush(heap, after_key)
            epsilon = bounded(charge - (word(states[child]["charges"]) - word(state["charges"])))
            fee_residuals[(i, action, child, charge)] = epsilon
    rows.sort(key=lambda r: (r["state_index"], r["fee"]))
    need(exact_sum(r["mass"] for r in rows) == 1 and calls == continuation + 1,
         "complete fixed-policy arrival/call identity")
    need(task_fees == exact_sum(r["mass"] * r["fee"] for r in rows),
         "terminal and edge-fee mean identity")
    need(len(rows) <= MAX_TERMINAL_HISTORIES, "terminal-cell cap")
    return dict(rows=rows, fixed_C_structure=structures, decisions_visited=len(visited),
                formal_edges_processed=formal_edges, formal_terminal_histories=terminal_histories,
                calls=calls, continuation=continuation, task_fees=task_fees,
                original_submit_probability=exact_sum(r["mass"] for r in rows if r["can_commit"]),
                zero_mass_cells=sum(r["mass"] == 0 for r in rows),
                per_edge_fee_residuals=[dict(before=i, action=a, child=j, fee=c, residual=e)
                                        for (i, a, j, c), e in sorted(fee_residuals.items())],
                terminal_fee_residuals={r["key"]: bounded(r["fee"] - r["owner_fee_word"]) for r in rows},
                all_action_support_expansion=False, Bellman_max_DP=0, Actor_calls=0)


def bind_audit_collection(nominal, audited):
    """No alternate-law lookup may extend, shrink, or change the frozen cells."""
    need(nominal["fixed_C_structure"] == audited["fixed_C_structure"],
         "C selected child/fee-word structure differs between laws")
    left, right = nominal["rows"], audited["rows"]
    need(len(left) == len(right), "formal terminal cell count")
    for a, b in zip(left, right):
        for key in ("key", "state_index", "fee", "can_commit", "original_action", "formal_histories", "owner_fee_word"):
            need(a[key] == b[key], "frozen terminal identity: " + key)
    return True
