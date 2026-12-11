#!/usr/bin/env python3
"""Replay one published WSP checkpoint with exact arithmetic, then repair one fault.

This is an independent mechanism reproduction on a 17-state known MDP. It does
not rerun the paper's LLM, Storm, or any Hepta production model. Source files are
read-only inputs, pinned by their Git object hashes; they are not evaluated as
Python. There is no training loop, random rollout, or numerical optimizer.
"""

from __future__ import annotations

import argparse
import ast
import copy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import re
from time import perf_counter_ns, process_time_ns


UPSTREAM_REPO = "https://github.com/LAVA-LAB/COOL-MC"
UPSTREAM_COMMIT = "4788369830edb55a2bed65ca9126dab53d3b4139"
SOURCE_OBJECTS = {
    "frozen_lake.prism": "52ad4872760e5e1d9669ed24b5780e551c72c691",
    "frozen_lake_wsp.md": "252155d3a9bbe6bab2435a8b6327a499d9760ea4",
    "wsp_step1.json": "8b749aa9c3e28753d04a425be8dda9b773b15a19",
    "wsp_mc.json": "47c4d27a91f640c1ebe5f2f545931dd4ebcea371",
    "command.txt": "84e8d3b61c8d88dee12970c8006bb8c14ef5e780",
}
ACTIONS = ["a0_left", "a1_down", "a2_right", "a3_up"]


def source_bytes(root: Path, name: str) -> bytes:
    raw = (root / name).read_bytes()
    # apply_patch or an HTTP text writer may add one terminal LF. No other byte
    # transformation is accepted; the exact upstream blob is recorded below.
    for candidate in (raw, raw[:-1] if raw.endswith(b"\n") else raw):
        got = hashlib.sha1(b"blob " + str(len(candidate)).encode() + b"\0" + candidate).hexdigest()
        if got == SOURCE_OBJECTS[name]:
            return candidate
    raise ValueError(f"upstream Git blob mismatch: {name}")


def expression(text: str, env: dict):
    """Evaluate only the arithmetic/Boolean subset used by the pinned PRISM file."""
    text = re.sub(r"\bfalse\b", "False", text)
    text = re.sub(r"\btrue\b", "True", text)
    text = re.sub(r"(?<![<>=!])=(?!=)", "==", text)
    text = text.replace("&", " and ").replace("|", " or ")

    def visit(node):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool):
                return node.value
            if isinstance(node.value, int):
                return F(node.value)
        if isinstance(node, ast.Name) and node.id in env:
            return env[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -visit(node.operand)
        if isinstance(node, ast.BinOp):
            lhs, rhs = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                return lhs + rhs
            if isinstance(node.op, ast.Sub):
                return lhs - rhs
            if isinstance(node.op, ast.Mult):
                return lhs * rhs
            if isinstance(node.op, ast.Div):
                return lhs / rhs
        if isinstance(node, ast.BoolOp):
            values = [bool(visit(value)) for value in node.values]
            if isinstance(node.op, ast.And):
                return all(values)
            if isinstance(node.op, ast.Or):
                return any(values)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            lhs, rhs = visit(node.left), visit(node.comparators[0])
            op = node.ops[0]
            if isinstance(op, ast.Eq):
                return lhs == rhs
            if isinstance(op, ast.LtE):
                return lhs <= rhs
            if isinstance(op, ast.GtE):
                return lhs >= rhs
        raise ValueError(f"unsupported PRISM expression node: {ast.dump(node)}")

    return visit(ast.parse(text.strip(), mode="eval").body)


def parse_transitions(source: str):
    source = re.sub(r"//[^\n]*", "", source)
    constants = {"control": F(33, 100), "start_position": F(0)}
    for name, value in re.findall(r"const\s+(?:int|double)\s+(\w+)\s*=\s*(.*?);", source):
        constants[name] = expression(value, constants)
    formulas = re.findall(r"formula\s+(\w+)\s*=\s*(.*?);", source)
    module = re.search(r"module agent(.*?)endmodule", source, re.S).group(1)
    commands = re.findall(r"\[(\w+)\]\s*(.*?)\s*->\s*(.*?);", module)
    transitions = {}
    for state in range(17):
        env = {**constants, "pos": F(state)}
        for name, value in formulas:
            env[name] = expression(value, env)
        for action, guard, rhs in commands:
            if not expression(guard, env):
                continue
            key = (state, ACTIONS.index(action))
            if key in transitions:
                raise ValueError("multiple enabled commands in pinned action/state")
            row = [F(0) for _ in range(17)]
            for term in re.split(r"\s+\+\s+", rhs):
                probability, update = term.split(":", 1) if ":" in term else ("1", term)
                target = re.fullmatch(r"\s*\(pos'=(.*?)\)\s*", update)
                if target is None:
                    raise ValueError("unsupported state update")
                destination = expression(target.group(1), env)
                p = expression(probability, env)
                if destination.denominator != 1 or not 0 <= destination < 17 or not 0 <= p <= 1:
                    raise ValueError("invalid transition")
                row[int(destination)] += p
            if sum(row) != 1:
                raise ValueError("non-stochastic transition")
            transitions[key] = row
    if len(transitions) != 68:
        raise ValueError("incomplete pinned model")
    return transitions


def logits(layers, state):
    h = [F(state)]
    for i, layer in enumerate(layers):
        if len(layer["W"]) != len(layer["b"]):
            raise ValueError("invalid bias shape")
        if any(len(row) != len(h) for row in layer["W"]):
            raise ValueError("invalid weight shape")
        h = [sum(F(str(w)) * x for w, x in zip(row, h)) + F(str(b))
             for row, b in zip(layer["W"], layer["b"])]
        if i + 1 != len(layers):
            h = [max(F(0), x) for x in h]
    if len(h) != 4:
        raise ValueError("action ABI mismatch")
    return h


def policy_of(layers):
    return [max(range(4), key=lambda a: logits(layers, state)[a]) for state in range(17)]


def solve(matrix, rhs):
    aug = [list(row) + [value] for row, value in zip(matrix, rhs)]
    for column in range(len(rhs)):
        pivot = next((r for r in range(column, len(rhs)) if aug[r][column]), None)
        if pivot is None:
            raise ValueError("singular reachable transient system")
        aug[column], aug[pivot] = aug[pivot], aug[column]
        scale = aug[column][column]
        aug[column] = [x / scale for x in aug[column]]
        for row in range(len(rhs)):
            if row != column:
                scale = aug[row][column]
                aug[row] = [a - scale * b for a, b in zip(aug[row], aug[column])]
    return [row[-1] for row in aug]


def reachability(transitions, policy):
    # Only states with a directed policy path to the target can have nonzero
    # reachability. Pruning zero classes avoids the non-unique Bellman solutions
    # that otherwise occur for closed non-target recurrent classes.
    can_reach = {15}
    changed = True
    while changed:
        changed = False
        for state in range(17):
            if state not in can_reach and any(p and target in can_reach
                    for target, p in enumerate(transitions[state, policy[state]])):
                can_reach.add(state)
                changed = True
    active = sorted(can_reach - {15})
    matrix, rhs = [], []
    for state in active:
        row = transitions[state, policy[state]]
        matrix.append([F(state == target) - row[target] for target in active])
        rhs.append(row[15])
    values = [F(0) for _ in range(17)]
    values[15] = F(1)
    for state, value in zip(active, solve(matrix, rhs)):
        values[state] = value
    for state in range(17):
        if state != 15:
            assert values[state] == action_value(transitions, state, policy[state], values)
    assert all(0 <= v <= 1 for v in values)
    return values


def action_value(transitions, state, action, values):
    return sum(p * v for p, v in zip(transitions[state, action], values))


def independent_grid_transitions():
    """A second construction from the grid geometry in the upstream description."""
    result = {}
    moves = [(0, -1), (1, 0), (0, 1), (-1, 0)]
    for state in range(17):
        for action in range(4):
            row = [F(0) for _ in range(17)]
            if state in (5, 7, 11, 12, 15, 16):
                row[16] = 1
            else:
                r, c = divmod(state, 4)
                for direction, probability in ((action, F(33, 100)),
                        ((action - 1) % 4, F(67, 200)), ((action + 1) % 4, F(67, 200))):
                    dr, dc = moves[direction]
                    rr, cc = r + dr, c + dc
                    destination = 4 * rr + cc if 0 <= rr < 4 and 0 <= cc < 4 else state
                    row[destination] += probability
            result[state, action] = row
    return result


def add_bump(layers, state, action, amplitude):
    if not 1 <= state <= 14:
        raise ValueError("interior lattice state required")
    if len(layers) != 2 or len(layers[0]["W"]) != 16:
        raise ValueError("unexpected feature family")
    if any(row != [1.0] or layers[0]["b"][k] != -float(k)
           for k, row in enumerate(layers[0]["W"])):
        raise ValueError("feature coordinates not the required lattice hinges")
    before = [logits(layers, s) for s in range(17)]
    for index, coefficient in ((state-1, 1), (state, -2), (state+1, 1)):
        layers[1]["W"][action][index] += int(amplitude * coefficient)
    after = [logits(layers, s) for s in range(17)]
    assert all(after[s][a] - before[s][a] == (amplitude if s == state and a == action else 0)
               for s in range(17) for a in range(4))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, default=Path(__file__).with_name("upstream"))
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("POLICY_REPLAY_RESULT.json"))
    args = parser.parse_args()
    started, cpu_started = perf_counter_ns(), process_time_ns()
    raw = {name: source_bytes(args.source_dir, name) for name in SOURCE_OBJECTS}
    transitions = parse_transitions(raw["frozen_lake.prism"].decode())
    assert transitions == independent_grid_transitions()
    model = json.loads(raw["wsp_step1.json"])["layers"]
    policy = policy_of(model)
    values = reachability(transitions, policy)
    reported = json.loads(raw["wsp_mc.json"])["results"][0]
    # The paper admits a 1e-4 model-checker tolerance. The original numeric
    # result is retained verbatim; our exact answer differs by ~1.2e-5. We do
    # not claim a bitwise Storm reproduction or attribute its cause untested.
    assert abs(float(values[0]) - reported) < 1e-4
    # An attained policy value that also satisfies every Bellman upper inequality
    # is an exact global upper bound, hence proves optimality for this finite MDP.
    assert all(values[s] >= action_value(transitions, s, a, values)
               for s in range(17) if s != 15 for a in range(4))

    # New controlled fault: change the action at state 8 only. Its location is
    # supplied to this experiment, not discovered by the repair procedure.
    # No upstream claim is made for this fault or repair.
    damaged = copy.deepcopy(model)
    add_bump(damaged, 8, 1, 20)
    damaged_policy = policy_of(damaged)
    damaged_values = reachability(transitions, damaged_policy)
    assert [s for s in range(17) if policy[s] != damaged_policy[s]] == [8]
    assert damaged_values[0] < values[0]

    # The repair chooses from the actual damaged policy's continuation values;
    # the original checkpoint weights are not the repair oracle.
    choice = max(range(4), key=lambda a: action_value(transitions, 8, a, damaged_values))
    current = logits(damaged, 8)
    amplitude = max(current) - current[choice] + 1
    assert amplitude.denominator == 1
    repaired = copy.deepcopy(damaged)
    add_bump(repaired, 8, choice, amplitude)
    repaired_policy = policy_of(repaired)
    repaired_values = reachability(transitions, repaired_policy)
    assert all(repaired_policy[s] == damaged_policy[s] for s in range(17) if s != 8)
    assert repaired_policy == policy and repaired_values == values
    changes_from_damaged = sum(before != after
        for old, new in zip(damaged, repaired)
        for old_row, new_row in zip(old["W"], new["W"])
        for before, after in zip(old_row, new_row))
    changes_from_original = sum(before != after
        for old, new in zip(model, repaired)
        for old_row, new_row in zip(old["W"], new["W"])
        for before, after in zip(old_row, new_row))
    assert changes_from_damaged == 3 and changes_from_original == 6
    original_ordered = sorted(logits(model, 8), reverse=True)
    repaired_ordered = sorted(logits(repaired, 8), reverse=True)

    result = {
        "profile": "published-wsp-known-mdp-replay-and-local-policy-repair-v1",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "upstream": {"repo": UPSTREAM_REPO, "commit": UPSTREAM_COMMIT,
                     "paper": "https://arxiv.org/abs/2611.11604", "git_blobs": SOURCE_OBJECTS,
                     "sha256": {name: hashlib.sha256(data).hexdigest() for name, data in raw.items()}},
        "scope": {"actual_published_checkpoint_replayed": True, "paper_llm_calls_repeated": False,
                  "storm_executed": False, "hepta_production_model_executed": False,
                  "synthetic_fault_injected_by_this_reproduction": True,
                  "fault_site_supplied_not_automatically_localized": True,
                  "gradients_used": False, "gpu_used": False, "authorizes_pouw_credit": False},
        "model": {"states": 17, "state_action_rows_checked": 68,
                  "weight_count": sum(sum(len(row) for row in layer["W"]) + len(layer["b"]) for layer in model),
                  "action_abi": ACTIONS, "control": "33/100", "probability_goal_exact": str(values[0]),
                  "probability_goal_float": float(values[0]), "upstream_reported_probability": reported,
                  "absolute_difference_from_upstream": abs(float(values[0]) - reported),
                  "paper_probability_tolerance": 1e-4,
                  "two_transition_constructions_agree_exactly": True,
                  "all_state_bellman_optimality_verified": True, "policy": policy},
        "new_fault_and_repair": {"changed_state": 8, "fault_action": ACTIONS[1],
                  "damaged_probability_exact": str(damaged_values[0]),
                  "damaged_probability_float": float(damaged_values[0]),
                  "continuation_greedy_action": ACTIONS[choice],
                  "repair_choice_inputs": "Repair action and amplitude use only the damaged checkpoint and known MDP. The original checkpoint constructs the fault and assesses initial/final policy.",
                  "repair_amplitude": str(amplitude),
                  "repair_output_weight_count_relative_damaged": changes_from_damaged,
                  "final_output_weight_count_relative_original": changes_from_original,
                  "repaired_probability_exact": str(repaired_values[0]),
                  "repaired_probability_float": float(repaired_values[0]),
                  "original_state8_action_margin": str(original_ordered[0] - original_ordered[1]),
                  "repaired_state8_action_margin": str(repaired_ordered[0] - repaired_ordered[1]),
                  "all_states_policy_and_reachability_restored": True,
                  "other_states_with_changed_reachability_under_fault":
                      [s for s in range(17) if s != 8 and damaged_values[s] != values[s]],
                  "all_other_state_logits_unchanged": True,
                  "all_other_state_policy_actions_unchanged": True},
        "wall_ns": perf_counter_ns() - started, "cpu_ns": process_time_ns() - cpu_started,
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
