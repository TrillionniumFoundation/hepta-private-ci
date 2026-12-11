"""Read-only numerical reference extracted from the reviewed known-MDP replay.
No original repair/main orchestration is imported.
"""

import ast
from fractions import Fraction as F
import hashlib
from pathlib import Path
import re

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
