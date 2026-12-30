"""Produce role specifications, straight-line HIA code and matched cases."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "action_certificate"))
from single import REF, ROLES, check, profile, source_files, verify

SHIFT = 12289
ANDROID = ("exact", "query_coverage_pct", "label_coverage_pct", "contains_phrase",
           "clickable", "touch_kind", "input_kind", "menu_corner", "overflow_corner",
           "kind_12", "offset", "used", "past", "ordinal")
SCHEMA = "hepta.lab.seven.discrete.v1"
PARAMS = ("role", "tag", "flags", "counts")


def canon(x):
    return json.dumps(x, separators=(",", ":"), sort_keys=True, ensure_ascii=True).encode("ascii")


def describe(src):
    data = source_files(src)
    weights, _, _ = verify(data)
    spec = json.loads(data["weights.json"])
    result = []
    for k, role in enumerate(ROLES):
        caps = profile(role)
        names = ANDROID if role == "android" else spec["inputs"]
        units = [("bit" if m == 1 else "percent" if m == 100 else "index") for m in caps]
        body = dict(schema=SCHEMA, role=role, index=k, names=names, limits=caps, units=units,
                    weights=weights[role], source_commit=REF["commit"],
                    source_sha256=REF["sha256"]["action_fields.json"],
                    normalization_divisors=[m*5 for m in caps], score_bias=SHIFT)
        digest = sha256(canon(body)).hexdigest()
        result.append(dict(body, digest=digest, tag=int(digest[:8], 16)))
    check(len(set(r["tag"] for r in result)) == len(result), "role tags")
    return json.loads(canon(result))


def layout(desc):
    bits = [0, 0]
    for m in desc["limits"]:
        lane = int(m > 1)
        width = m.bit_length()
        yield lane, bits[lane], width
        bits[lane] += width
        check(bits[lane] <= 32, "word overflow")


def pack(desc, values):
    check(type(values) in (tuple, list) and len(values) == len(desc["limits"]), "feature count")
    words = [0, 0]
    for v, m, (lane, bit, _) in zip(values, desc["limits"], layout(desc)):
        check(type(v) is int and 0 <= v <= m, "feature bounds")
        words[lane] |= v << bit
    return [desc["index"], desc["tag"], *words]


def want(row, values):
    return SHIFT+sum(a*b for a, b in zip(values, row["weights"]))


def work(rows):
    cases = []
    rng = random.Random(0xE87790)
    def case(args, expected=0):
        cases.append(dict(function="score", arguments=args,
                          expected=dict(status="returned", values=[expected])))
    for row in rows:
        caps, w = row["limits"], row["weights"]
        panel = [[0]*len(w), caps, [m*(q < 0) for m,q in zip(caps,w)],
                 [m*(q > 0) for m,q in zip(caps,w)]]
        panel.extend([[rng.randrange(m+1) for m in caps] for _ in range(18)])
        for values in panel:
            case(pack(row, values), want(row, values))
        k, tag, a, b = pack(row, caps)
        for r in rows:
            if r["index"] != k:
                case([r["index"], tag, a, b])
                case([k, r["tag"], a, b])
        case([7, tag, a, b])
        case([k, tag ^ 1, a, b])
        case([k, tag, a | 0x80000000, b])
        case([k, tag, a, b | 0x80000000])
        case([k, tag, 1 << (10 if k == 6 else 17), 0])
        case([k, tag, 0, 1 << (23 if k == 6 else 6)])
        if k == 6:
            for bad in (101, 101 << 7, 93 << 16):
                case([k, tag, 0, bad])
    case([0xffffffff]*4)
    return dict(schema="hepta.hia.agent.workload.v1", cases=cases, warmup_iterations=1, repetitions=4)


def build(rows, shared):
    """Unsigned code. Every checked operation is safe even on invalid inputs."""
    ops, cache = [], {}
    def var(label, typ="u32"):
        return dict(name=label, type=typ)
    def emit(op, *args, value=None):
        if type(args[0] if args else None) is int:
            raise ValueError("literal requires const")
        key = (op, args, value)
        if key in cache:
            return cache[key]
        name = "v" + str(len(ops))
        typ = "bool" if op.startswith(("compare.", "bool.")) else "u32"
        ops.append(dict(op=op, args=list(args), attrs={} if value is None else {"value":value},
                        out=[var(name, typ)]))
        cache[key] = name
        return name
    def lit(v):
        return emit("const", value=v)
    def combine(guards):
        expr = guards[0]
        for more in guards[1:]:
            expr = emit("bool.and", expr, more)
        return expr
    def limb(lane, bit, width):
        arg = PARAMS[2+lane]
        if bit:
            arg = emit("int.shr.checked", arg, lit(bit))
        return emit("bit.and", arg, lit((1 << width)-1))
    zero = lit(0)
    out = zero
    for row in rows:
        k = row["index"]
        guards = [emit("compare.eq", "role", lit(k)), emit("compare.eq", "tag", lit(row["tag"])),
                  emit("compare.lt", "flags", lit(1 << (10 if k == 6 else 17))),
                  emit("compare.lt", "counts", lit(1 << (23 if k == 6 else 6)))]
        terms = []
        for w, m, (lane, bit, width) in zip(row["weights"], row["limits"], layout(row)):
            if m < (1 << width)-1:
                guards.append(emit("compare.le", limb(lane, bit, width), lit(m)))
            if not w:
                continue
            if shared and lane == 0:
                masked = emit("bit.and", "flags", lit(1 << bit))
                product = emit("select", emit("compare.eq", masked, zero), zero, lit(abs(w)))
            else:
                x = limb(lane, bit, width)
                product = x if abs(w) == 1 else emit("int.mul.checked", x, lit(abs(w)))
            terms.append((w, product))
        # Negative shared web terms (visited, ordinal, current) first.
        if shared:
            terms.sort(key=lambda t: 0 if t[0] == -4096 else 1 if t[0] == -1 else 2)
        result = lit(SHIFT)
        for w, product in terms:
            result = emit("int.add.checked" if w > 0 else "int.sub.checked", result, product)
        out = emit("select", combine(guards), result, out)
    params = [var(name) for name in PARAMS]
    block = dict(id="entry", params=params, ops=ops, term=dict(op="ret", values=[out]))
    fun = dict(name="score", params=params, returns=["u32"], effects=["trap"],
               entry="entry", blocks=[block])
    return dict(schema="hepta.hia.program.v8", module="discrete_action", functions=[fun])


def files(src):
    rows = describe(src)
    workload = work(rows)
    objective = json.loads((HERE.parent/"step_hia"/"goal.json").read_bytes())
    cost = json.loads((HERE.parent/"step_hia"/"cost.json").read_bytes())
    cost["expected_invocations"] = str(len(workload["cases"]))
    return dict(bindings=rows, workload=workload, base=build(rows, False), shared=build(rows, True),
                cost=cost, goal=objective)


def regenerate(src, write=False):
    digests = {}
    for name, body in files(src).items():
        path = HERE / (name+".json")
        b = canon(body)
        if write:
            path.write_bytes(b)
        check(path.read_bytes() == b, "stale "+name)
        digests[name] = sha256(b).hexdigest()
    return digests


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    print(json.dumps(regenerate(args.source, args.write), indent=2))
