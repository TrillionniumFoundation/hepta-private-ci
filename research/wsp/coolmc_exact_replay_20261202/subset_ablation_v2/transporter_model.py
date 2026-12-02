"""Independent fixed transporter semantics and a checked PRISM-source interpreter.

The interpreter accepts only the pinned single-module, integer/Boolean language
fragment. It never imports or executes upstream agent or shell entrypoints.
"""
import ast
from collections import deque
from fractions import Fraction
import re

FEATURES = ("done", "fuel", "jobs_done", "passenger", "passenger_dest_x",
            "passenger_dest_y", "passenger_loc_x", "passenger_loc_y", "x", "y")
ACTIONS = ("DROP", "EAST", "NORTH", "PICK_UP", "SOUTH", "WEST")
INITIAL = (0, 10, 0, 0, 0, 0, 0, 4, 2, 2)
CORNERS = ((0, 4), (0, 0), (4, 4), (3, 0))


def change(state, **updates):
    row = list(state)
    for key, value in updates.items():
        row[FEATURES.index(key)] = int(value)
    return tuple(row)


def manual_edges(state, limit):
    done, fuel, jobs, passenger, _, _, _, _, x, y = state
    gas = (x, y) == (1, 2)
    if gas:
        return {a: {change(state, x=x+dx, y=y+dy, fuel=10): Fraction(1)}
                for a, dx, dy in (("NORTH", 0, 1), ("EAST", 1, 0),
                                  ("SOUTH", 0, -1), ("WEST", -1, 0))}
    if fuel == 0:
        return {a: {change(state, done=1): Fraction(1)} for a in ACTIONS}
    if done or jobs == limit:
        return {}
    edges = {a: {change(state, x=min(4, max(0, x+dx)),
                        y=min(4, max(0, y+dy)), fuel=fuel-1): Fraction(1)}
             for a, dx, dy in (("NORTH", 0, 1), ("EAST", 1, 0),
                               ("SOUTH", 0, -1), ("WEST", -1, 0))}
    # These guards use PRISM constants, not the similarly named random variables.
    if (x, y) == (0, 4) and not passenger:
        edges["PICK_UP"] = {change(state, passenger=1, fuel=fuel-1): Fraction(1)}
    if (x, y) == (0, 0) and passenger:
        edges["DROP"] = {
            change(state, passenger=0, fuel=fuel-1, jobs_done=jobs+1,
                   passenger_loc_x=px, passenger_loc_y=py,
                   passenger_dest_x=dx, passenger_dest_y=dy): Fraction(1, 16)
            for px, py in CORNERS for dx, dy in CORNERS}
    return edges


def expression(source):
    text = re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", source))
    text = re.sub(r"(?<![<>=!])=(?!=)", "==", text)
    text = text.replace("&", " and ").replace("|", " or ")
    tree = ast.parse(text.strip(), mode="eval")
    allowed = (ast.Expression, ast.Name, ast.Load, ast.Constant, ast.BinOp,
               ast.Add, ast.Sub, ast.Mult, ast.BoolOp, ast.And, ast.Or,
               ast.UnaryOp, ast.USub, ast.Not, ast.Compare, ast.Eq,
               ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE)
    if any(not isinstance(node, allowed) for node in ast.walk(tree)):
        raise ValueError("unsupported PRISM expression")
    if any(isinstance(node, ast.Constant) and type(node.value) not in (int, bool)
           for node in ast.walk(tree)):
        raise ValueError("noninteger PRISM constant")
    return compile(tree, "<pinned-prism-expression>", "eval")


class SourceModel:
    def __init__(self, source, limit):
        clean = re.sub(r"//[^\n]*", "", source)
        self.constants = {"MAX_JOBS": limit, "MAX_FUEL": 10}
        for key, value in re.findall(r"const int (\w+)\s*=\s*([^;]+);", clean):
            self.constants[key] = eval(expression(value), {"__builtins__": {}}, self.constants)
        self.formulas = [(key, expression(value))
                         for key, value in re.findall(r"formula (\w+)\s*=\s*([^;]+);", clean)]
        module = clean.split("module taxi", 1)[1].split("endmodule", 1)[0]
        declarations = re.findall(r"(\w+)\s*:\s*(?:\[[^\]]+\]|bool)\s*init\s*([^;]+);", module)
        initial = {key: int(eval(expression(value), {"__builtins__": {}}, self.constants))
                   for key, value in declarations}
        if set(initial) != set(FEATURES) or tuple(initial[k] for k in FEATURES) != INITIAL:
            raise ValueError("initial PRISM valuation mismatch")
        self.commands = []
        for action, guard, body in re.findall(r"\[([A-Z_]+)\]\s*(.*?)\s*->\s*(.*?);", module, re.S):
            if action not in ACTIONS:
                raise ValueError("unexpected action")
            matches = list(re.finditer(r"(\d+/\d+)\s*:", body))
            branches = [(Fraction(m[1]), body[m.end():matches[i+1].start() if i+1 < len(matches) else len(body)])
                        for i, m in enumerate(matches)] if matches else [(Fraction(1), body)]
            parsed = []
            for mass, updates in branches:
                assignments = re.findall(r"\((\w+)'\s*=\s*([^()]+)\)", updates)
                residue = re.sub(r"\(\w+'\s*=\s*[^()]+\)", "", updates)
                if residue.strip(" \r\n\t&+") or not assignments:
                    raise ValueError("unsupported PRISM updates")
                if len({k for k, _ in assignments}) != len(assignments):
                    raise ValueError("duplicate simultaneous assignment")
                parsed.append((mass, [(k, expression(v)) for k, v in assignments]))
            if sum(p for p, _ in parsed) != 1:
                raise ValueError("PRISM probability mass")
            self.commands.append((action, expression(guard), parsed))
        if len(self.commands) != 20:
            raise ValueError("unexpected source command count")

    def edges(self, state):
        scope = {**self.constants, **dict(zip(FEATURES, state))}
        for name, code in self.formulas:
            scope[name] = eval(code, {"__builtins__": {}}, scope)
        output = {}
        for action, guard, branches in self.commands:
            if not eval(guard, {"__builtins__": {}}, scope):
                continue
            if action in output:
                raise ValueError("overlapping source commands under one label")
            targets = {}
            for mass, assignments in branches:
                updates = {k: eval(code, {"__builtins__": {}}, scope) for k, code in assignments}
                target = change(state, **updates)
                targets[target] = targets.get(target, Fraction(0))+mass
            output[action] = targets
        return output


def enumerate_graph(source, limit):
    parsed = SourceModel(source, limit)
    pending, seen, graph = deque([INITIAL]), {INITIAL}, {}
    compared = 0
    while pending:
        state = pending.popleft()
        if len(seen) > 20000:
            raise ValueError("fixed state budget exceeded")
        # PCTL right operand wins, including if it also violates the left operand.
        if state[2] == limit:
            graph[state] = {}
            continue
        first, second = manual_edges(state, limit), parsed.edges(state)
        if first != second:
            raise ValueError("independent PRISM transition disagreement: "+repr(state))
        compared += len(first)
        graph[state] = first
        for targets in first.values():
            if sum(targets.values()) != 1 or any(p <= 0 for p in targets.values()):
                raise ValueError("transition law invalid")
            for target in targets:
                if target not in seen:
                    seen.add(target)
                    pending.append(target)
    return graph, compared


def exact_values(graph, selected, limit, reserve):
    """Deterministic within-job edges; every stochastic DROP increases jobs."""
    values = {}
    cycles = []
    def evaluate(start):
        trail, active = [], set()
        state = start
        while state not in values:
            if state[2] == limit:
                values[state] = Fraction(1)
                break
            if reserve and state[3] and state[1] < reserve:
                values[state] = Fraction(0)
                break
            if state in active:
                values[state] = Fraction(0)
                cycles.append(state)
                break
            choices = graph[state]
            if not choices:
                values[state] = Fraction(0)
                break
            edges = choices[selected[state]]
            if len(edges) != 1:
                if any(t[2] <= state[2] for t in edges):
                    raise ValueError("stochastic edge outside the acyclic job counter proof")
                values[state] = sum((mass*evaluate(t) for t, mass in edges.items()), Fraction(0))
                break
            target, mass = next(iter(edges.items()))
            if mass != 1:
                raise ValueError("nonunit deterministic transition")
            active.add(state)
            trail.append(state)
            state = target
        result = values[state]
        for prior in reversed(trail):
            values[prior] = result
        return result
    for state in graph:
        evaluate(state)
    # An independent Bellman substitution checks every returned exact value.
    for state, value in values.items():
        if state[2] == limit:
            expected = Fraction(1)
        elif (reserve and state[3] and state[1] < reserve) or not graph[state]:
            expected = Fraction(0)
        else:
            expected = sum((p*values[t] for t, p in graph[state][selected[state]].items()), Fraction(0))
        if value != expected or not 0 <= value <= 1:
            raise ValueError("exact Bellman verification failed")
    return values, len(cycles)
