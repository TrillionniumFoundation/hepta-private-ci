"""Compile a fitted tree to two small HIA ABIs, with a total rejection table."""

import ctypes
import hashlib
import subprocess
from pathlib import Path

import hepta
from build_order import COMPILER
from emit import compile_hia
from policy_tree import MENU, PATHS, Tree
from select_rule import sha

BAD = 255
BUY = 100
ROLES = ("order", "advance")
CHARGE = "credits"
BYTE = ctypes.c_uint8


def check_toolchain():
    checkout = Path(hepta.__file__).resolve().parents[1]
    actual = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=checkout, text=True
    ).strip()
    if actual != COMPILER:
        raise ValueError("wrong HIA compiler revision")
    subprocess.run(
        [
            "git",
            "diff",
            "--quiet",
            "--exit-code",
            "HEAD",
            "--",
            "hepta",
            "docs/HIA_*ABI.json",
        ],
        cwd=checkout,
        check=True,
    )
    return actual


def index(plan):
    if len(plan) != 4:
        raise ValueError("four roots required")
    for t in plan:
        if type(t) is not Tree:
            raise ValueError("wrong encoding")
        t.validate()
    nodes = [(i, (), (), t) for i, t in enumerate(plan)]
    order = []
    link = []
    for b, path, seen, t in nodes:
        if not t.tails:
            order.append({0: t.step})
            link.append({})
            continue
        order.append({0: BUY + 2 * (t.step - 1) + int(t.read)})
        move = {}
        for i, child in enumerate(t.tails):
            code = 2 + i if t.read else 1
            move[code] = len(nodes)
            nodes.append((b, (*path, t.step), (*seen, code), child))
        link.append(move)
    if len(nodes) > 28:
        raise ValueError("oversized decision tree")
    return tuple(nodes), {ROLES[0]: order, ROLES[1]: link}


def lower(name, rows):
    constants = sorted(
        {
            BAD,
            *range(len(rows)),
            *(v for row in rows for pair in row.items() for v in pair),
        }
    )
    code = [
        f"fn {name}(node:u8,item:u8) -> (u8) effects(trap) entry(entry)",
        "block entry(*)",
    ]
    code.extend(f"  k{i}:u8 = const {i}" for i in constants)
    fallback = "k255"
    for i, table in enumerate(rows):
        if not table:
            continue
        cell = "k255"
        for item, result in table.items():
            code.append(f"  ok{i}_{item}:bool = compare.eq(item,k{item})")
            code.append(f"  v{i}_{item}:u8 = select(ok{i}_{item},k{result},{cell})")
            cell = f"v{i}_{item}"
        code.append(f"  same{i}:bool = compare.eq(node,k{i})")
        code.append(f"  answer{i}:u8 = select(same{i},{cell},{fallback})")
        fallback = f"answer{i}"
    code.extend((f"  ret({fallback})", "end"))
    return "\n".join(code) + "\n"


def source(tables):
    return (
        "hia-asm.v2 hepta.hia.program.v8 ndu_recourse\n"
        + "".join(lower(k, v) for k, v in tables.items())
    ).encode()


def charge():
    return {
        CHARGE: [
            {j: a.cost for j, a in enumerate(MENU) if a.path == path} for path in PATHS
        ]
    }


def compile_all(folder, name, tables):
    folder.mkdir(mode=0o700, exist_ok=True)
    program = source(tables)
    filepath = folder / (name + ".hia")
    binary = folder / (name + ".so")
    with filepath.open("xb") as f:
        f.write(program)
    evidence = compile_hia(program, binary, tuple(tables))
    evidence["source"] = hashlib.sha256(program).hexdigest()
    image = ctypes.CDLL(str(binary.resolve()))
    coverage = {}
    for key, rows in tables.items():
        op = getattr(image, key)
        op.argtypes = [BYTE, BYTE]
        op.restype = BYTE
        allowed = 0
        for i in range(256):
            for j in range(256):
                result = op(i, j)
                expected = rows[i].get(j, BAD) if i < len(rows) else BAD
                if result != expected:
                    raise ArithmeticError((key, i, j))
                allowed += int(result != BAD)
        coverage[key] = {"allowed": allowed, "tested": 65536}
    evidence["coverage"] = coverage
    return evidence


class Program:
    def __init__(self, folder, name, tables, record):
        path = folder / (name + ".so")
        if (
            sha(path) != record["shared"]
            or hashlib.sha256(source(tables)).hexdigest() != record["source"]
        ):
            raise ValueError("unbound program")
        self.image = ctypes.CDLL(str(path.resolve()))
        self.ops = {}
        self.calls = dict.fromkeys(tables, 0)
        for role in tables:
            fn = getattr(self.image, role)
            fn.argtypes = [BYTE, BYTE]
            fn.restype = BYTE
            self.ops[role] = fn

    def call(self, role, i, j):
        if role not in self.ops or any(
            type(v) is not int or v not in range(256) for v in (i, j)
        ):
            raise ValueError("invalid wire type")
        self.calls[role] += 1
        result = self.ops[role](i, j)
        if result == BAD:
            raise ValueError("rejected state")
        return result


def price_proof(nodes, training):
    from policy_tree import AT, PRICE, SCALE, integer
    from recursive_value import transform

    cond = training.conditional
    pairs = [
        integer(p[:, None] * transform(q, 1.0), p, PRICE)
        for p, q in zip(cond, training.q, strict=True)
    ]
    values = []
    for b, path, seen, tree in nodes:
        tab, bill = pairs[b]
        support = [
            s
            for s in range(4)
            if all(
                event == 1 or event == 2 + int(bool(s & g))
                for g, event in zip(path, seen, strict=True)
            )
        ]
        ids = AT[path]
        gains = tab[support][:, ids].sum(0)
        fallback = int(ids[gains.argmax()])
        now = int(gains.max())
        value = 0
        for s in support:
            t = tree
            while t.tails:
                if t.read:
                    value -= int(bill[s])
                t = t.tails[int(t.read and bool(t.step & s))]
            value += int(tab[s, t.step])
        if not tree.tails and (tree.step != fallback or value != now):
            raise ArithmeticError("nonoptimal delivery")
        mass = cond[b, support].sum()
        live = (float(now / SCALE / mass), float(value / SCALE / mass))
        if (live[1] > live[0] + 1e-12) != bool(tree.tails):
            raise ArithmeticError("owner margin disagreement")
        values.append((fallback, *live))
    return values
