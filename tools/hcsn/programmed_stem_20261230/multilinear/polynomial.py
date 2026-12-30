"""A bounded polynomial compiler using fixed-point ready gates on signed radix-256 limbs."""
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
LIB = HERE.parent / "ready_circuit"
PINS = {
    "DECODE_WEIGHTS.json": "baf4b06c914ef6496dc8af2ebae95f87fbb86ff7d5f27d4d66ad18a8f0074d2d",
    "decode.py": "0fd08f7d30431c8d9433a3742dea9315d59773b38199b669aec56cf47cacf9d9",
    "circuit.py": "89156457ed219f619a1eca1c6b3df5583db2310523e46a1a167772c0768423f9",
    "gain.py": "5a00412fcc30dd90a4c421092e03e9cef4c47b853146d797c30a7349f5dd12d9",
}
Q = 1 << 24
S = 1 << 15
RADIX = 256
UNIT = 1 << 32
CENTER = 510
MAX_DEGREE = 4


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def upstream():
    for name, digest in PINS.items():
        check(sha((LIB/name).read_bytes()) == digest, "unexpected upstream " + name)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(LIB))
    try:
        import decode
        check(Path(decode.__file__).resolve() == LIB/"decode.py", "wrong decode module")
    finally:
        sys.path.pop(0)
        sys.dont_write_bytecode = previous
    weights = json.loads((LIB/"DECODE_WEIGHTS.json").read_text())
    check(weights["hold"] == 4 and weights["unit"] == Q, "wrong scales")
    return decode, weights


def make_tables():
    """Fold only one-dimensional responses, using valid representatives of each sum."""
    api, weights = upstream()
    r = np.arange(-CENTER, CENTER+1, dtype=np.int64)
    left = r//2
    right = r-left
    a, b = np.zeros_like(r), np.zeros_like(r)
    for block in weights["blocks"]:
        net = block["parent"]
        qs = np.column_stack([left, right, np.zeros_like(r)])*(Q//RADIX)
        qd = qs*np.array([1, -1, 1])
        a += net["readout"][0]*api.certified_hidden(qs, net, 4)[:, 0]
        b += net["readout"][1]*api.certified_hidden(qd, net, 4)[:, 1]
    return {"product": [a.tolist(), b.tolist()],
            "affine": [(2*r*UNIT).tolist(), (r*UNIT).tolist()]}


def verify_tables(tables):
    api, weights = upstream()
    result = {}
    for base in (256, 512):
        axis = np.arange(1-base, base, dtype=np.int64)
        x, y = (a.ravel() for a in np.meshgrid(axis, axis))
        q = np.column_stack([x, y, np.zeros_like(x)])*(Q//base)
        raw = api.product(q, weights, False, True)
        unit = (Q//base)**2
        err = abs(raw-x*y*unit)
        wrong = (raw+unit//2)//unit != x*y
        i = int(np.argmax(err))
        result[str(base)] = {"pairs": len(x), "max_residual": int(err[i]),
                             "half_unit": unit//2, "wrong": int(wrong.sum()),
                             "worst_pair": [int(x[i]), int(y[i])]}
        if base == RADIX:
            a, b = np.array(tables["product"], dtype=np.int64)
            check(np.array_equal(raw, a[x+y+CENTER]+b[x-y+CENTER]), "folded path")
            check(not wrong.any() and int(err.max()) < unit//2, "limb mismatch")
            g, h = np.array(tables["affine"], dtype=np.int64)
            check(np.array_equal(g[x+y+CENTER]+h[x-y+CENTER], (3*x+y)*UNIT), "affine")
        else:
            check(wrong.any(), "unexpected larger base result")
    return result


def compile_program(formulas):
    """Map each output name to terms [numerator, denominator, list_of_input_lags]."""
    check(isinstance(formulas, dict) and formulas, "empty program")
    nodes, cache = [], {}

    def materialize(key):
        if key in cache:
            return cache[key]
        degree = len(key)
        if degree == 1:
            node = {"degree": 1, "lag": key[0]}
        else:
            mid = degree//2
            l = materialize(key[:mid])
            r = materialize(key[mid:])
            node = {"degree": degree, "left": l, "right": r}
        cache[key] = len(nodes)
        nodes.append(node)
        return cache[key]

    heads = {}
    den = UNIT
    for name in sorted(formulas):
        check(type(name) is str and name and formulas[name], "invalid task")
        coeff = {}
        for numerator, denominator, lags in formulas[name]:
            check(type(numerator) is int and type(denominator) is int and denominator > 0, "coefficient")
            check(type(lags) in (tuple, list) and len(lags) <= MAX_DEGREE, "degree")
            check(all(type(k) is int and 0 <= k <= 4095 for k in lags), "lag range")
            column = 0 if not lags else 1 + materialize(tuple(sorted(lags)))
            value = Fraction(numerator, denominator)
            den = math.lcm(den, value.denominator)
            coeff[column] = coeff.get(column, 0) + value
        heads[name] = coeff
    matrix = [[int(row.get(col, 0)*den) for col in range(len(nodes)+1)]
              for row in heads.values()]
    return {"outputs": list(heads), "nodes": nodes, "denominator": den, "readout": matrix}


def split(x, degree):
    """Use sign-magnitude limbs, including -32768 and intermediate exact products."""
    check(int(abs(x).max()) <= S**degree, "input magnitude")
    sign = np.sign(x)
    mag = abs(x)
    return [sign*((mag >> (8*k)) & 255) for k in range(2*degree)]


def pair_reduce(left, right, a, b):
    out = np.zeros_like(left[0])
    for i, x in enumerate(left):
        for j, y in enumerate(right):
            z = (a[x+y+CENTER]+b[x-y+CENTER]+UNIT//2) >> 32
            out += z << (8*(i+j))
    return out


def features(samples, program, table):
    """Return integer time sums in common units, never accumulating fourth powers in i64."""
    check(samples.ndim == 2 and samples.size and samples.dtype == np.int64, "expected i64 matrix")
    check(samples.min() >= -S and samples.max() <= S, "PCM outside symmetric domain")
    n, length = samples.shape
    a, b = np.asarray(table, dtype=np.int64)
    check(a.shape == b.shape == (2*CENTER+1,), "response size")
    check(max(int(abs(a).max()), int(abs(b).max())) < 2**61, "response scale")
    sums = [np.full(n, length*S**4, dtype=object)]
    values = []
    limbs = {}
    pairs = 0
    nodes = program["nodes"]
    for k, node in enumerate(nodes):
        d = node["degree"]
        if d == 1:
            shift = node["lag"]
            v = np.zeros_like(samples)
            if not shift:
                v = samples
            elif shift < length:
                v[:, shift:] = samples[:, :-shift]
        else:
            i, j = node["left"], node["right"]
            check(0 <= i < k and 0 <= j < k and d <= 4, "invalid graph")
            check(d == nodes[i]["degree"] + nodes[j]["degree"], "invalid degree")
            for idx in (i, j):
                if idx not in limbs:
                    limbs[idx] = split(values[idx], nodes[idx]["degree"])
            v = pair_reduce(limbs[i], limbs[j], a, b)
            pairs += len(limbs[i])*len(limbs[j])
        check(int(v.min()) >= -S**d and int(v.max()) <= S**d, "node overflow")
        values.append(v)
        sums.append(v.sum(axis=1, dtype=object)*S**(4-d))
    return np.column_stack(sums), pairs


def readout(sums, program, coeff=None):
    matrix = program["readout"] if coeff is None else coeff
    rows = np.asarray(matrix, dtype=object)
    check(rows.shape == (len(program["outputs"]), sums.shape[1]), "readout dimensions")
    return sums @ rows.T, int(sums[0, 0])*program["denominator"]


def infer(samples, program, table, coeff=None):
    sums, count = features(samples, program, table)
    return (*readout(sums, program, coeff), count)
