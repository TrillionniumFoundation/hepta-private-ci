"""Inductive must-facts on verified, unsigned, readbuf/mutbuf leaf functions.

An edge renames facts through its actual arguments. Merges take intersections.
A successfully completed check only licenses later accesses. There are no
calls, length-changing operations, or assumptions about foreign allocation
sizes beyond the lengths received by the original ABI wrappers.
"""
from collections import defaultdict, deque
from itertools import product

from .hia_program_native import HIAProgramNativeRejected


MEMORY = {"buffer.load": 1, "buffer.store": 1, "buffer.load.u64.le": 8, "buffer.store.u64.le": 8}
MAXIMUM = {"usize": 2**64-1, "u64": 2**64-1, "u32": 2**32-1, "u8": 255, "bool": 1}
LOANS = {"readbuf", "mutbuf"}


def need(ok, message):
    if not ok:
        raise HIAProgramNativeRejected("E_HIA_LEAF: " + message)


def successors(term):
    if term["op"] == "jump":
        return ((None, term),)
    if term["op"] == "branch":
        return ((True, term["then"]), (False, term["else"]))
    return ()


def learned(ops, cond, taken):
    """Facts true on a particular side of an unsigned length comparison."""
    defs = {op["out"][0]["name"]: op for op in ops if op["out"]}
    lengths = {x: op["args"][0] for x, op in defs.items() if op["op"] == "buffer.len"}
    constants = {x: op["attrs"]["value"] for x, op in defs.items() if op["op"] == "const"}
    todo, seen, facts = [cond], set(), set()
    while todo:
        name = todo.pop()
        if name in seen or name not in defs:
            continue
        seen.add(name)
        op = defs[name]
        kind, args = op["op"], op["args"]
        if kind == "bool.and" and taken:
            todo.extend(args)
        elif kind == ("compare.lt" if taken else "compare.ge") and args[1] in lengths:
            facts.add(("fits", lengths[args[1]], args[0], 1))
        elif kind == "compare.eq" and taken:
            for a, b in (args, args[::-1]):
                if a in lengths and b in constants:
                    facts.add(("size", lengths[a], constants[b]))
                if a in lengths and b in lengths:
                    facts.add(("same", lengths[a], lengths[b]))
    return facts


def propagated(facts, edge, params):
    # Only relationships whose operands travel on this exact edge survive.
    rename = defaultdict(list)
    for arg, param in zip(edge["args"], params, strict=True):
        rename[arg].append(param["name"])
    out = set()
    for row in facts:
        if row[0] == "size":
            out.update(("size", x, row[2]) for x in rename[row[1]])
        else:
            out.update((row[0], x, y, *row[3:]) for x, y in product(rename[row[1]], rename[row[2]]))
        need(len(out) <= 512, "edge relation budget")
    return out


def transfer(block, incoming, blocks):
    facts, actions = set(incoming), {}
    high = {p["name"]: MAXIMUM[p["type"]] for p in block["params"] if p["type"] in MAXIMUM}
    aliases = defaultdict(set)
    for row in incoming:
        if row[0] == "same":
            # Equal lengths imply equal valid index sets, never pointer equality.
            aliases[row[1]].add(row[2])
    for index, op in enumerate(block["ops"]):
        kind, args = op["op"], op["args"]
        if kind in MEMORY:
            buf, pos = args[:2]
            width = MEMORY[kind]
            for name in sorted({buf, *aliases[buf]}):
                if any(row[0] == "fits" and row[1:3] == (name, pos) and row[3] >= width for row in facts):
                    actions[index] = "prior-range"
                    break
                if any(row[:2] == ("size", name) and high[pos] + width <= row[2] for row in facts):
                    actions[index] = "known-length"
                    break
            facts.add(("fits", buf, pos, width))
        if not op["out"]:
            continue
        dest = op["out"][0]
        limit = MAXIMUM[dest["type"]]
        maximum = limit
        if kind == "const":
            maximum = int(op["attrs"]["value"])
        elif kind == "int.cast":
            maximum = min(limit, high[args[0]])
        elif kind in ("int.add.checked", "int.add.wrap", "int.mul.wrap"):
            a, b = args
            whole = high[a]*high[b] if kind == "int.mul.wrap" else high[a]+high[b]
            maximum = min(limit, whole)
            if kind == "int.add.checked" and dest["type"] == "usize":
                if whole <= limit or any(row[0] == "fits" and row[2] == a and high[b] <= row[3]
                                         for row in facts):
                    # In mathematical integers, a + width <= length <= USIZE_MAX.
                    actions[index] = "no-carry"
        high[dest["name"]] = maximum
    outgoing = []
    term = block["term"]
    for taken, edge in successors(term):
        extra = learned(block["ops"], term["cond"], taken) if taken is not None else set()
        target = edge["target"]
        outgoing.append((target, propagated(facts | extra, edge, blocks[target]["params"])))
    return actions, outgoing


def check_certificate(fn, entry, actions):
    """Check base case and every edge implication, including loop backedges."""
    blocks = {block["id"]: block for block in fn["blocks"]}
    need(set(entry) == set(actions) == set(blocks) and entry[fn["entry"]] == set(), "entry facts")
    for name, block in blocks.items():
        allowed, exits = transfer(block, entry[name], blocks)
        need(allowed == actions[name], "unjustified check deletion")
        for target, available in exits:
            need(entry[target] <= available, "unproved fact at merge or backedge")


def analyze(fn):
    blocks = {block["id"]: block for block in fn["blocks"]}
    start = fn["entry"]
    entry, actions = {start: set()}, {}
    queue = deque([start])
    remaining = 8192
    while queue:
        remaining -= 1
        need(remaining >= 0, "dataflow budget")
        name = queue.popleft()
        actions[name], exits = transfer(blocks[name], entry[name], blocks)
        for target, incoming in exits:
            if target not in entry or not entry[target] <= incoming:
                entry[target] = incoming if target not in entry else entry[target] & incoming
                queue.append(target)
    check_certificate(fn, entry, actions)
    return entry, actions
