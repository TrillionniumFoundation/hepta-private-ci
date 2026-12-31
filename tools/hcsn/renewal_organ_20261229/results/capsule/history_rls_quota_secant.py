"""Whole-distribution CPU HIA v9 guard. No archive or model deserialization."""
import argparse, hashlib, json, math, os, random, runpy, sys
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["CUDA_VISIBLE_DEVICES"] = ""
ROOT = Path(__file__).resolve().parent
Q = 1 << 24
N = 72


def check(ok, msg="verification"):
    if not ok:
        raise ValueError(msg)


def digest(x):
    return hashlib.sha256(x).hexdigest()


def generate():
    lines = ["hia-asm.v1 hepta.hia.program.v9 hcsn_posterior_secant"]
    def names(tag):
        return [tag + str(j) for j in range(N)]
    def expr(t, name, *args, extra=""):
        x = "v" + str(len(lines))
        lines.append("  " + x + ":" + t + " = " + name + "(" + ",".join(args) + ")" + extra)
        return x
    def const(v):
        return expr("i64", "const", extra=' {"value":' + str(v) + '}')
    def binary(name, x, y):
        return expr("i64", "int." + name + ".checked", x, y)
    def add(x, y): return binary("add", x, y)
    def sub(x, y): return binary("sub", x, y)
    def mul(x, y): return binary("mul", x, y)
    def div(x, y): return binary("div", x, y)
    def lt(x, y): return expr("bool", "compare.lt", x, y)
    def eq(x, y): return expr("bool", "compare.eq", x, y)
    def both(x, y): return expr("bool", "bool.and", x, y)
    def either(x, y): return expr("bool", "bool.or", x, y)
    def choose(c, x, y): return expr("i64", "select", c, x, y)
    def args(a): return ",".join(x + ":i64" for x in a)
    def block(name, a): lines.append("block " + name + "(" + args(a) + ")")
    def edge(name, a): return name + "(" + ",".join(a) + ")"
    def ret(a): lines.append("  ret(" + ",".join(a) + ")")
    args0 = ["s"] + names("x") + names("y")
    lines.append("fn certify(" + args(args0) + ") -> (" + ",".join(["i64"] * (N + 2)) + ") effects(trap) entry(start)")
    block("start", args0)
    zero, mass = const(0), const(Q)
    valid = both(lt(const(-1), "s"), lt("s", const(6)))
    # Range check before any integer multiplication, subtraction or division.
    for x in args0[1:]:
        valid = both(valid, both(lt(zero, x), lt(x, mass)))
    lines.append("  branch " + valid + " " + edge("compute", args0) + " invalid()")
    a, b = names("p"), names("q")
    block("compute", ["stage"] + a + b)
    zero, one, mass = const(0), const(1), const(Q)
    k = mul(const(6), add("stage", one))
    ps = qs = chi = pmax = qmax = pi = qi = zero
    local = eq(one, one)
    for j, (p, q) in enumerate(zip(a, b)):
        idx = const(j)
        ps, qs = add(ps, p), add(qs, q)
        delta = sub(p, q)
        square = mul(delta, delta)
        def upper(den):
            return div(add(square, sub(den, one)), den)
        simple = upper(q)
        pair = add(p, q)
        below = upper(pair)
        above = add(upper(mul(q, const(4))), upper(add(pair, pair)))
        tighter = choose(lt(q, p), above, below)
        chi = add(chi, choose(lt(tighter, simple), tighter, simple))
        local = both(local, either(lt(idx, k), eq(p, q)))
        up, uq = lt(pmax, p), lt(qmax, q)
        pi, qi = choose(up, idx, pi), choose(uq, idx, qi)
        pmax, qmax = choose(up, p, pmax), choose(uq, q, qmax)
    normalized = both(eq(ps, mass), eq(qs, mass))
    winner = either(lt(pi, k), eq(pi, qi))
    ok = both(both(local, winner), lt(chi, const(Q // 200 + 1)))
    status = choose(normalized, choose(ok, one, zero), const(-1))
    ret([status, choose(normalized, chi, zero)] +
        [choose(normalized, choose(ok, q, p), zero) for p, q in zip(a, b)])
    block("invalid", [])
    ret([const(-1)] + [const(0)] * (N + 1))
    lines.append("end")
    return "\n".join(lines) + "\n"


def oracle(stage, p, q):
    if (not 0 <= stage < 6 or len(p) != N or len(q) != N or
            any(not 0 < x < Q for x in p + q) or sum(p) != Q or sum(q) != Q):
        return [-1, 0] + [0] * N
    k = (stage + 1) * 6
    i, j = p.index(max(p)), q.index(max(q))
    def term(x, y):
        def ub(d):
            return ((x - y)**2 + d - 1) // d
        return min(ub(y), ub(x+y) if x <= y else ub(4*y) + ub(2*(x+y)))
    c = sum(term(x, y) for x, y in zip(p, q))
    ok = c <= Q // 200 and (i < k or i == j) and p[k:] == q[k:]
    if ok:
        kl = math.fsum(x * math.log(x / y) / Q for x, y in zip(p, q))
        check(kl <= c / Q + 1e-15 and c / Q <= 0.005)
    return [int(ok), c] + (q if ok else p)


def inputs():
    rng = random.Random(4771)
    p = [Q // N] * N
    p[-1] += Q - sum(p)
    yield "same", 0, p, p
    for s in (-1, 6, 2**63 - 1, -(2**63)):
        yield "stage", s, p, p
    for x in (0, -1, Q, 2**63 - 1, -(2**63), p[0] + 1):
        z = p.copy()
        z[0] = x
        yield "parent", 0, z, p
        yield "proposal", 5, p, z
    # All other checks except the one under examination pass.
    for pos, tag in ((0, "winner"), (70, "inactive")):
        z = p.copy()
        z[pos] += 1 if pos == 70 else p[-1] - p[0]
        z[pos + 1 if pos == 0 else 69] -= z[pos] - p[pos]
        yield tag, 0, p, z
    for s in range(6):
        k = 6 * (s + 1)
        for j in range(12):
            vals = [rng.randint(1, 1000) for _ in range(N)]
            p = [1 + (Q - N) * x // sum(vals) for x in vals]
            p[0] += Q - sum(p)
            z = p.copy()
            a, b = rng.sample(range(k), 2)
            amount = (z[a] - 1) * (1 + j % 4) // 4
            z[a] -= amount
            z[b] += amount
            yield "move", s, p, z


def run(tool):
    dep = ROOT / "history_rls_q23_hia.py"
    check(digest(dep.read_bytes()) == "778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")
    compiler = runpy.run_path(str(dep))["deps"](tool)
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_runtime import execute_program, _Machine
    src = generate()
    program = assemble_program(src)
    results = {}
    machine = None
    cpu_checks = 0
    for i, (kind, stage, p, q) in enumerate(inputs()):
        args = [stage] + p + q
        expected = oracle(stage, p, q)
        if machine is None or machine.steps > 990000:
            machine = _Machine(program, 1000000, 4096, None, 256)
        got = list(machine.invoke(machine.functions["certify"], tuple(args)))
        check(got == expected, "HIA mismatch")
        if i in (0, 1, 16, 17, 18, 19, 22):
            check(list(execute_program(program, "certify", args)["result"]) == expected, "public API")
            cpu_checks += 1
        table = results.setdefault(kind, [0, 0, 0])
        table[expected[0] + 1] += 1
    return dict(program_sha256=digest(src.encode()), compiler=compiler, fixed_mass=Q,
                chi_budget=Q // 200, public_api=cpu_checks,
                columns=["invalid", "fallback", "accept"], results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("tool", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = run(args.tool)
    if args.check:
        check((ROOT / "history_rls_quota_secant.hepta").read_text() == generate())
        check(json.loads((ROOT / "history_rls_quota_secant.json").read_bytes()) == report)
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
