"""Evaluate small pure SSA diamonds for one byte and four scalar states.

The original diamond remains reachable for all other states. No skipped
operation may trap, touch memory, call a function or consult another value.
"""
from dataclasses import dataclass
import operator

from .hia_leaf_facts import MAXIMUM, LOANS


BINARY = {
    "compare.lt": operator.lt, "compare.le": operator.le, "compare.eq": operator.eq,
    "compare.ne": operator.ne, "compare.gt": operator.gt, "compare.ge": operator.ge,
    "bit.and": operator.and_, "bit.or": operator.or_, "bit.xor": operator.xor,
    "bool.and": operator.and_, "bool.or": operator.or_, "int.add.wrap": operator.add,
    "int.sub.wrap": operator.sub, "int.mul.wrap": operator.mul,
}


@dataclass(frozen=True)
class Transition:
    state: str
    join: str
    low: str
    high: str
    raw: bytes


def pure(op):
    kind = op["op"]
    return (kind in BINARY or kind in ("const", "select", "bool.not", "bit.not") or
            (kind == "int.cast" and op["attrs"]["mode"] == "wrap"))


def evaluate(ops, values):
    for op in ops:
        kind = op["op"]
        args = [values[a] for a in op["args"]]
        result = op["out"][0]
        if any(x is None for x in args):
            return False
        if kind in BINARY:
            value = BINARY[kind](*args)
        elif kind == "const":
            value = op["attrs"]["value"]
        elif kind == "select":
            value = args[1] if args[0] else args[2]
        elif kind == "bool.not":
            value = int(not args[0])
        elif kind == "bit.not":
            value = ~args[0]
        elif kind == "int.cast":
            value = args[0]
        else:
            return False
        values[result["name"]] = int(value) & MAXIMUM[result["type"]]
    return True


def transition(leaf, start):
    """Prove the skipped paths preserve all passthrough slots and two bytes."""
    term, ops = start["term"], start["ops"]
    if (term["op"] != "branch" or not ops or ops[0]["op"] != "buffer.load" or
            id(ops[0]) not in leaf.omit or not all(map(pure, ops[1:]))):
        return None
    states = [p["name"] for p in start["params"] if p["type"] == "u32"]
    if len(states) != 1:
        return None
    state, byte = states[0], ops[0]["out"][0]["name"]
    if not all(type(leaf.locations[x, 0]) is str for x in (state, *ops[0]["args"])):
        return None
    paths = {}
    for key in ("then", "else"):
        edge = term[key]
        arm = leaf.blocks[edge["target"]]
        jump = arm["term"]
        if jump["op"] != "jump" or not all(map(pure, arm["ops"])):
            return None
        target = leaf.blocks[jump["target"]]
        params = target["params"]
        if len(params) < 2 or [p["type"] for p in params[-2:]] != ["u8", "u32"]:
            return None
        mapping = {p["name"]: x for p, x in zip(arm["params"], edge["args"], strict=True)}
        for arg, p in zip(jump["args"][:-2], params[:-2], strict=True):
            old = mapping.get(arg)
            if old not in {x["name"] for x in start["params"]}:
                return None
            for word in range(2 if p["type"] in LOANS else 1):
                if leaf.locations[old, word] != leaf.locations[p["name"], word]:
                    return None
        paths[key] = arm, mapping
    left, right = (a["term"]["target"] for a, _ in paths.values())
    if left != right or len(ops) + sum(len(a["ops"]) for a, _ in paths.values()) > 96:
        return None
    lo, hi = (leaf.locations[p["name"], 0] for p in leaf.blocks[left]["params"][-2:])
    if type(lo) is not str or type(hi) is not str or lo == hi:
        return None
    rows = bytearray()
    for value in range(256):
        for carry in range(4):
            env = {p["name"]: None for p in start["params"]}
            env[byte], env[state] = value, carry
            if not evaluate(ops[1:], env) or env[term["cond"]] is None:
                return None
            arm, mapping = paths["then" if env[term["cond"]] else "else"]
            local = {dst: env[src] for dst, src in mapping.items()}
            if not evaluate(arm["ops"], local):
                return None
            pair = [local[x] for x in arm["term"]["args"][-2:]]
            if any(x is None or not 0 <= x < 256 for x in pair):
                return None
            rows.extend(pair)
    return Transition(leaf.locations[state, 0], left, lo, hi, bytes(rows))
