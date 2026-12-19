#!/usr/bin/python3
"""Independent Colab wrapper for the frozen continuous solver; no GPU/model/network."""
import datetime, hashlib, json, math, os, platform, resource, stat, sys, time, traceback
from fractions import Fraction as F
from pathlib import Path

BASE = Path.cwd().resolve()
OUT = BASE / "continuous_signed_originals_v1"
SCRIPT = Path(__file__).resolve()
CORE = Path("embedded_continuous_signed_core.py")
CORE_TEXT = "\"\"\"Bounded exact-rational continuous signed square-root inner solver; no I/O.\"\"\"\nfrom fractions import Fraction as F\nfrom math import isqrt\nimport re\nimport time\n\nBITS, ROOT_BITS = 1024, 48\nMAX_WORK, MAX_ITERS, MAX_NEW_NODES = 200000, 8192, 160\nMAX_WATER, MAX_BRACKET, MAX_DEPTH, MAX_CASE_NODES = 40, 32, 20, 32\n\nclass Limit(RuntimeError):\n    pass\n\nclass DomainError(ValueError):\n    pass\n\nclass Budget:\n    def __init__(self, deadline):\n        self.deadline = deadline\n        self.work = self.iterations = self.nodes = self.cases = 0\n        self.sqrt_calls = self.max_bits = self.local_water_caps = 0\n        self.kind_counts = {}\n    def tick(self, kind):\n        if time.monotonic() >= self.deadline:\n            raise Limit(\"shared_deadline\")\n        if self.work >= MAX_WORK:\n            raise Limit(\"shared_work\")\n        if kind == \"iteration\" and self.iterations >= MAX_ITERS:\n            raise Limit(\"shared_iterations\")\n        if kind == \"node\" and self.nodes >= MAX_NEW_NODES:\n            raise Limit(\"shared_new_nodes\")\n        self.work += 1\n        self.kind_counts[kind] = self.kind_counts.get(kind, 0) + 1\n        if kind == \"iteration\": self.iterations += 1\n        if kind == \"node\": self.nodes += 1\n        if kind == \"sqrt\": self.sqrt_calls += 1\n    def state(self):\n        return {\"work\": self.work, \"iterations\": self.iterations,\n                \"new_node_attempts\": self.nodes, \"cases\": self.cases,\n                \"sqrt_calls\": self.sqrt_calls, \"max_attempted_fraction_bits\": self.max_bits,\n                \"local_water_caps\": self.local_water_caps,\n                \"kind_counts\": dict(self.kind_counts)}\n\ndef rat(value, max_den=1 << 16):\n    if type(value) not in (list, tuple) or len(value) != 2:\n        raise DomainError(\"rational_pair\")\n    n, d = value\n    if type(n) is not int or type(d) is not int:\n        raise DomainError(\"rational_integer\")\n    if abs(n) > (1 << 20) or not 1 <= d <= max_den:\n        raise DomainError(\"rational_input_bound\")\n    return F(n, d)\n\ndef problem(spec):\n    if type(spec) is not dict or set(spec) != {\"name\", \"h\", \"d\", \"R\", \"tol\"}:\n        raise DomainError(\"problem_fields\")\n    if type(spec[\"name\"]) is not str or not re.fullmatch(\"[a-z0-9_]{1,48}\", spec[\"name\"]):\n        raise DomainError(\"name\")\n    if type(spec[\"h\"]) is not list or type(spec[\"d\"]) is not list:\n        raise DomainError(\"coefficient_lists\")\n    if not 1 <= len(spec[\"h\"]) <= 4 or len(spec[\"h\"]) != len(spec[\"d\"]):\n        raise DomainError(\"dimension\")\n    h, d = [rat(x) for x in spec[\"h\"]], [rat(x) for x in spec[\"d\"]]\n    R, tol = rat(spec[\"R\"]), rat(spec[\"tol\"], 1 << 20)\n    if any(abs(x) > 32 for x in h + d) or not 0 <= R <= 4:\n        raise DomainError(\"coefficient_or_R_bound\")\n    if not F(1, 1 << 20) <= tol <= 1:\n        raise DomainError(\"tolerance_bound\")\n    return h, d, R, tol\n\ndef bounded(x, b):\n    size = max(x.numerator.bit_length(), x.denominator.bit_length())\n    b.max_bits = max(b.max_bits, size)\n    if size > BITS:\n        raise Limit(\"rational_bit_limit\")\n    return x\n\ndef op(b, sign, x, y):\n    b.tick(\"rational\")\n    if sign == \"+\": out = x + y\n    elif sign == \"-\": out = x - y\n    elif sign == \"*\": out = x * y\n    elif sign == \"/\" and y != 0: out = x / y\n    else: raise ArithmeticError(\"invalid rational operation\")\n    return bounded(out, b)\n\ndef total(b, values):\n    out = F(0)\n    for v in values: out = op(b, \"+\", out, v)\n    return out\n\ndef root(x, b):\n    b.tick(\"sqrt\")\n    if x < 0: raise ArithmeticError(\"negative radicand\")\n    bounded(x, b)\n    scale = 1 << ROOT_BITS\n    n = (x.numerator << (2 * ROOT_BITS)) // x.denominator\n    k = isqrt(n)\n    exact = k * k * x.denominator == (x.numerator << (2 * ROOT_BITS))\n    lo, hi = F(k, scale), F(k if exact else k + 1, scale)\n    if not (lo * lo <= x <= hi * hi):\n        raise ArithmeticError(\"directed square root\")\n    return bounded(lo, b), bounded(hi, b)\n\ndef value(h, d, q, b):\n    low = high = F(0)\n    for hi, di, qi in zip(h, d, q):\n        lo, up = root(qi, b)\n        lin = op(b, \"*\", hi, qi)\n        a, z = (lo, up) if di >= 0 else (up, lo)\n        low = op(b, \"+\", low, op(b, \"+\", lin, op(b, \"*\", di, a)))\n        high = op(b, \"+\", high, op(b, \"+\", lin, op(b, \"*\", di, z)))\n    return low, high\n\ndef dual_data(h, d, P, nu, b):\n    a, terms = [], []\n    for i in P:\n        gap = op(b, \"-\", nu, h[i])\n        if gap <= 0: raise ArithmeticError(\"dual domain\")\n        c = op(b, \"/\", op(b, \"*\", d[i], d[i]), op(b, \"*\", F(4), gap))\n        terms.append(c)\n        a.append(op(b, \"/\", c, gap))\n    return a, total(b, a), total(b, terms)\n\ndef positive(h, d, P, s, tol, b):\n    zero = [F(0)] * len(h)\n    if s == 0:\n        return {\"q\": zero, \"low\": F(0), \"upper\": F(0), \"nu\": None, \"C\": None}\n    if not P: raise ArithmeticError(\"empty positive budget\")\n    H, step = max(h[i] for i in P), F(1)\n    for _ in range(MAX_BRACKET):\n        b.tick(\"iteration\")\n        nu = op(b, \"+\", H, step)\n        a, A, C = dual_data(h, d, P, nu, b)\n        if A <= s: break\n        step = op(b, \"*\", step, F(2))\n    else:\n        raise Limit(\"positive_bracket_limit\")\n    left, right, best = H, nu, None\n    for k in range(MAX_WATER):\n        b.tick(\"iteration\")\n        if k:\n            nu = op(b, \"/\", op(b, \"+\", left, right), F(2))\n            a, A, C = dual_data(h, d, P, nu, b)\n        q = list(zero)\n        for i, ai in zip(P, a):\n            q[i] = op(b, \"*\", s, op(b, \"/\", ai, A))\n        low, _ = value(h, d, q, b)\n        upper = op(b, \"+\", op(b, \"*\", nu, s), C)\n        if best is None:\n            best = {\"q\": q, \"low\": low, \"upper\": upper, \"nu\": nu, \"C\": C}\n        else:\n            if low > best[\"low\"]: best.update(q=q, low=low)\n            if upper < best[\"upper\"]: best.update(upper=upper, nu=nu, C=C)\n        if best[\"low\"] > best[\"upper\"]: raise ArithmeticError(\"positive interval\")\n        if best[\"upper\"] - best[\"low\"] <= tol or A == s:\n            return best\n        if A > s: left = nu\n        else: right = nu\n    b.local_water_caps += 1\n    return best\n\ndef point(h, d, P, R, j, x, tol, b):\n    pos = positive(h, d, P, op(b, \"-\", R, x), tol, b)\n    q = list(pos[\"q\"])\n    if j is not None: q[j] = x\n    low, evaluated_upper = value(h, d, q, b)\n    if j is None:\n        upper = pos[\"upper\"]\n    else:\n        one = [F(0)] * len(h)\n        one[j] = x\n        _, f_upper = value(h, d, one, b)\n        upper = op(b, \"+\", pos[\"upper\"], f_upper)\n    return {\"q\": q, \"low\": low, \"upper\": upper, \"evaluated_upper\": evaluated_upper,\n            \"nu\": pos[\"nu\"], \"C\": pos[\"C\"]}\n\ndef leaf(h, d, P, R, tol, j, a, z, depth, parent, cap, ident, b):\n    b.tick(\"node\")\n    center = op(b, \"/\", op(b, \"+\", a, z), F(2))\n    radius = op(b, \"/\", op(b, \"-\", z, a), F(2))\n    p = point(h, d, P, R, j, center, tol, b)\n    endpoint = []\n    for x in (a, z):\n        q = [F(0)] * len(h); q[j] = x\n        endpoint.append(value(h, d, q, b)[1])\n    nu, C = p[\"nu\"], p[\"C\"]\n    dual = max(op(b, \"+\", op(b, \"+\", op(b, \"*\", nu, op(b, \"-\", R, x)), C), u)\n               for x, u in zip((a, z), endpoint))\n    Lcoef = op(b, \"+\", max(abs(h[i]) for i in P), abs(h[j]))\n    Kcoef = op(b, \"+\", total(b, (d[i] for i in P)), abs(d[j]))\n    sqrt_radius_upper = root(radius, b)[1]\n    modulus = op(b, \"+\", p[\"upper\"],\n                 op(b, \"+\", op(b, \"*\", Lcoef, radius),\n                    op(b, \"*\", Kcoef, sqrt_radius_upper)))\n    node = {\"id\": ident, \"parent\": parent, \"j\": j, \"a\": a, \"b\": z, \"depth\": depth,\n            \"upper\": min(cap, dual, modulus), \"method\": \"dual_chord_modulus_parent\",\n            \"nu\": nu, \"C\": C, \"endpoint_f_upper\": endpoint, \"center_upper\": p[\"upper\"],\n            \"radius_root_upper\": sqrt_radius_upper, \"dual_upper\": dual, \"modulus_upper\": modulus}\n    return node, p\n\ndef solve(spec, budget):\n    h, d, R, tol = problem(spec)\n    if budget.cases >= 16: raise DomainError(\"shared_case_limit\")\n    budget.cases += 1\n    m, P, J = len(h), [i for i, x in enumerate(d) if x > 0], [i for i, x in enumerate(d) if x <= 0]\n    q0 = [F(0)] * m; q0[0] = R\n    # Fixed O(m) fallback: input arithmetic < 160 bits; no root/iteration is needed.\n    low = h[0] * R + min(F(0), d[0]) * (R + 1)\n    coarse = R * max(h) + (R + 1) * sum((max(F(0), x) for x in d), F(0))\n    if R == 0: low = coarse = F(0)\n    chosen, pure_upper, nodes, active, vertices = q0, coarse, [], [], []\n    initial = {\"lower\": low, \"upper\": coarse, \"q\": list(q0),\n               \"root_bound\": \"0 <= sqrt(R) <= R+1; R=0 handled exactly\"}\n    pure = None\n    transitions = []\n    before = budget.state()\n\n    def upper_now():\n        return max([pure_upper] + [nodes[i][\"upper\"] for i in active])\n    def update(p):\n        nonlocal low, chosen\n        if p[\"low\"] > low:\n            low, chosen = p[\"low\"], list(p[\"q\"])\n    def finish(reason):\n        upper = upper_now()\n        if low > upper or any(x < 0 for x in chosen) or sum(chosen, F(0)) != R:\n            raise ArithmeticError(\"retained enclosure or feasible allocation\")\n        return {\"name\": spec[\"name\"], \"P\": P, \"J\": J, \"R\": R, \"tolerance\": tol,\n                \"lower\": low, \"upper\": upper, \"gap\": upper - low, \"q\": chosen,\n                \"pure_cover_upper\": pure_upper,\n                \"tolerance_met\": upper - low <= tol, \"stop_reason\": reason,\n                \"initial\": initial, \"vertices\": vertices, \"pure_positive\": pure,\n                \"nodes\": nodes, \"active_node_ids\": list(active), \"transitions\": transitions,\n                \"budget_before\": before, \"budget_after\": budget.state(),\n                \"gradient_claim\": False, \"global_NDU_or_model_claim\": False}\n\n    if R == 0: return finish(\"zero_budget_exact\")\n    if P:\n        for j in J:\n            ident = len(nodes)\n            nodes.append({\"id\": ident, \"parent\": None, \"j\": j, \"a\": F(0), \"b\": R,\n                          \"depth\": 0, \"upper\": coarse, \"method\": \"bootstrap_global_bound\"})\n            active.append(ident)\n    try:\n        for i in range(m):\n            vq = [F(0)] * m; vq[i] = R\n            vlow, vup = value(h, d, vq, budget)\n            vertices.append({\"channel\": i, \"low\": vlow, \"upper\": vup})\n            update({\"low\": vlow, \"q\": vq})\n        if not P:\n            pure_upper = max(v[\"upper\"] for v in vertices)\n            return finish(\"all_nonpositive_vertices\")\n        inner_tol = op(budget, \"/\", tol, F(16))\n        pure = point(h, d, P, R, None, F(0), inner_tol, budget)\n        pure_upper = min(coarse, pure[\"upper\"])\n        update(pure)\n        while upper_now() - low > tol:\n            budget.tick(\"iteration\")\n            if not active or pure_upper >= max(nodes[i][\"upper\"] for i in active):\n                return finish(\"positive_local_limit\")\n            current_id = max(active, key=lambda i: (nodes[i][\"upper\"], -i))\n            current = nodes[current_id]\n            a, z, j, depth = current[\"a\"], current[\"b\"], current[\"j\"], current[\"depth\"]\n            if current[\"method\"] == \"bootstrap_global_bound\":\n                count = 1\n                intervals = [(a, z, depth)]\n            else:\n                if depth >= MAX_DEPTH: return finish(\"interval_depth_limit\")\n                middle = op(budget, \"/\", op(budget, \"+\", a, z), F(2))\n                count = 2\n                intervals = [(a, middle, depth + 1), (middle, z, depth + 1)]\n            if len(nodes) + count > MAX_CASE_NODES:\n                return finish(\"case_node_limit\")\n            replacements, points = [], []\n            for x, y, dep in intervals:\n                n, p = leaf(h, d, P, R, inner_tol, j, x, y, dep, current_id,\n                            current[\"upper\"], len(nodes) + len(replacements), budget)\n                replacements.append(n); points.append(p)\n            # Commit only after every child is fully constructed; exceptions retain parent coverage.\n            active.remove(current_id)\n            for n, p in zip(replacements, points):\n                nodes.append(n); active.append(n[\"id\"]); update(p)\n            transitions.append({\"parent\": current_id, \"children\": [n[\"id\"] for n in replacements],\n                                \"lower\": low, \"upper\": upper_now()})\n        return finish(\"requested_tolerance\")\n    except Limit as exc:\n        return finish(str(exc))\n"
CORE_SHA = "c7d4785e98beceb497c0c249f92492814c227e2ba42d8789a759842861aad7ff"
START, CAP, RESERVE = time.monotonic(), 2 << 20, 128 << 10
FILES, TOTAL, CREATED, REF_ROOTS = {}, 0, False, 0
REPORT = {"schema": "hepta.continuous-signed-inner.colab-reference.v1", "passed": False,
          "cases": [], "active": None, "checks": 0, "error": None,
          "RNG_calls": 0, "grid_enumerations": 0, "model_or_HIA_accepted": False,
          "passed_means_interval_checks_not_all_tolerances": True,
          "source_environment_probe_git": "1847bf32ecd10bb0fe54c712f1e9d09a18abdf23",
          "effective_cgroup_limits_proven": False, "GPU_used": False,
          "source_binding_authority": "normal router intent plus external exact readback"}

def need(ok, message):
    REPORT["checks"] += 1
    if not ok: raise RuntimeError(message)

def pack(x):
    if isinstance(x, F): return [str(x.numerator), str(x.denominator)]
    if type(x) is dict: return {k: pack(v) for k, v in x.items()}
    if type(x) in (list, tuple): return [pack(v) for v in x]
    return x

def encode(x):
    return (json.dumps(pack(x), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")

def version(s):
    return ":".join(str(x) for x in (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns))

def source(path, expected):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        a = os.fstat(fd)
        need(path.resolve() == path and stat.S_ISREG(a.st_mode) and a.st_nlink == 1
             and 0 < a.st_size <= 65536, "bounded source")
        raw = os.read(fd, a.st_size + 1)
        need(len(raw) == a.st_size and version(a) == version(os.fstat(fd))
             == version(os.stat(path, follow_symlinks=False)), "stable source")
        digest = hashlib.sha256(raw).hexdigest()
        need(expected is None or digest == expected, "source SHA")
        return raw, {"bytes": len(raw), "sha256": digest, "version": version(a)}
    finally: os.close(fd)

def put(name, x, final=False):
    global TOTAL
    raw = encode(x)
    need(name not in FILES and "/" not in name and len(FILES) < 32, "fresh output")
    need(len(raw) <= (512 << 10) and TOTAL + len(raw) <= CAP - (0 if final else RESERVE), "output cap")
    fd = os.open(OUT / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    a = os.fstat(fd)
    try:
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1, "regular output")
        pos = 0
        while pos < len(raw):
            n = os.write(fd, raw[pos:]); need(n > 0, "short write"); pos += n
        os.fsync(fd)
    finally:
        z = os.fstat(fd)
        TOTAL += z.st_size
        FILES[name] = (z.st_dev, z.st_ino, z.st_size)
        os.close(fd)

def make(name, h, d, R=(1, 1), tol=(1, 256)):
    def pairs(v): return [list(x) if type(x) in (tuple, list) else [x, 1] for x in v]
    return {"name": name, "h": pairs(h), "d": pairs(d), "R": list(R), "tol": list(tol)}

CASES = [
    make("zero_r", [2, -1, 0, 3], [1, -2, 0, 4], (0, 1)),
    make("nonpositive_tie", [2, -1, 2, 0], [0, 0, 0, 0], (3, 2)),
    make("negative_vertex", [0, 0], [-1, -2], (2, 1)),
    make("positive_norm", [0, 0, 0, 0], [1, 2, 3, 4]),
    make("positive_shift", [(1, 3), (1, 3)], [(1, 2), (3, 2)], (9, 4)),
    make("zero_active", [0, 1], [1, 0]),
    make("negative_inactive", [0, 0], [1, -1]),
    make("negative_active", [0, (95, 96)], [1, (-1, 4)]),
]
TAIL = make("budget_exhausted_tail", [0, 0, 0, 0], [1, 1, 1, 1])

def ref_root(x):
    global REF_ROOTS
    need(type(x) is F and x >= 0 and max(x.numerator.bit_length(), x.denominator.bit_length()) <= 2048,
         "independent root domain")
    need(REF_ROOTS < 700, "independent reference root budget")
    REF_ROOTS += 1
    scale = 1 << 96
    a = math.isqrt((x.numerator << 192) // x.denominator)
    exact = a * a * x.denominator == x.numerator << 192
    low, high = F(a, scale), F(a if exact else a + 1, scale)
    need(low * low <= x <= high * high, "independent directed root")
    return low, high

def reference(name):
    if name == "zero_r": return F(0), F(0)
    if name == "nonpositive_tie": return F(3), F(3)
    if name == "negative_vertex":
        a, z = ref_root(F(2)); return -z, -a
    if name == "positive_norm": return ref_root(F(30))
    if name == "positive_shift":
        a, z = ref_root(F(45, 8)); return F(3, 4) + a, F(3, 4) + z
    exact = {"zero_active": F(5, 4), "negative_inactive": F(1),
             "negative_active": F(31, 30), "budget_exhausted_tail": F(2)}
    return exact[name], exact[name]

def reference_value(h, d, q):
    low = high = F(0)
    for hi, di, qi in zip(h, d, q):
        a, z = ref_root(qi)
        if di < 0: a, z = z, a
        low += hi * qi + di * a
        high += hi * qi + di * z
    return low, high

def dual_C(h, d, P, nu):
    need(type(nu) is F and nu > max(h[i] for i in P), "independent dual domain")
    return sum((d[i] * d[i] / (4 * (nu - h[i])) for i in P), F(0))

def ref_one(h, d, x):
    a, z = ref_root(x)
    return (h*x+d*a, h*x+d*z) if d >= 0 else (h*x+d*z, h*x+d*a)

def verify(spec, result):
    h, d = [F(*x) for x in spec["h"]], [F(*x) for x in spec["d"]]
    R, tol = F(*spec["R"]), F(*spec["tol"])
    P, J = [i for i, x in enumerate(d) if x > 0], [i for i, x in enumerate(d) if x <= 0]
    low, upper, q = result["lower"], result["upper"], result["q"]
    need(result["P"] == P and result["J"] == J and result["R"] == R
         and result["tolerance"] == tol, "fixed problem interpretation")
    need(len(q) == len(h) and all(type(x) is F and x >= 0 for x in q)
         and sum(q, F(0)) == R, "actual exact feasible allocation")
    ql, qu = reference_value(h, d, q)
    vl, vu = reference(spec["name"])
    need(low <= ql <= qu <= upper and low <= vl <= vu <= upper, "independent analytic optimum and selected value")
    need(result["gap"] == upper-low and result["tolerance_met"] == (upper-low <= tol), "honest tolerance")
    coarse = R*max(h)+(R+1)*sum((max(F(0), x) for x in d), F(0)) if R else F(0)
    expected_low = h[0]*R+min(F(0), d[0])*(R+1) if R else F(0)
    need(result["initial"]["upper"] == coarse and result["initial"]["lower"] == expected_low, "fallback bounds")
    for v in result["vertices"]:
        xq = [F(0)]*len(h); xq[v["channel"]] = R
        a, z = reference_value(h, d, xq)
        need(v["low"] <= a <= z <= v["upper"], "independent vertex value")
    pure = result["pure_positive"]
    pure_bound = coarse
    if pure is not None:
        C = dual_C(h, d, P, pure["nu"])
        need(pure["C"] == C and pure["upper"] == pure["nu"]*R+C, "positive dual value")
        need(sum(pure["q"], F(0)) == R and all(x >= 0 for x in pure["q"])
             and all(pure["q"][i] == 0 for i in J), "positive feasible support")
        a, z = reference_value(h, d, pure["q"])
        need(pure["low"] <= a <= z <= pure["upper"], "positive primal/dual")
        pure_bound = min(coarse, pure["upper"])
    elif not P and len(result["vertices"]) == len(h):
        pure_bound = max(v["upper"] for v in result["vertices"])
    need(result["pure_cover_upper"] == pure_bound, "pure coverage bound")
    nodes = result["nodes"]
    need(len(nodes) <= 32 and all(n["id"] == i for i, n in enumerate(nodes)), "node identity/bound")
    active = set()
    for n in nodes:
        j, a, z = n["j"], n["a"], n["b"]
        need(j in J and 0 <= a < z <= R, "branch interval")
        if n["parent"] is None:
            need(P and n["method"] == "bootstrap_global_bound" and a == 0 and z == R
                 and n["upper"] == coarse, "initial branch coverage")
            active.add(n["id"]); continue
        need(0 <= n["parent"] < n["id"], "parent precedes child")
        parent = nodes[n["parent"]]
        need(parent["j"] == j and parent["a"] <= a < z <= parent["b"], "typed subinterval")
        C = dual_C(h, d, P, n["nu"])
        need(C == n["C"], "independent dual constant")
        for x, u in zip((a, z), n["endpoint_f_upper"]):
            need(u >= ref_one(h[j], d[j], x)[1], "directed convex endpoints")
        du = max(n["nu"]*(R-x)+C+u for x, u in zip((a, z), n["endpoint_f_upper"]))
        center, radius = (a+z)/2, (z-a)/2
        need(n["center_upper"] >= n["nu"]*(R-center)+C+ref_one(h[j], d[j], center)[1],
             "center value upper")
        rr = n["radius_root_upper"]
        need(rr >= 0 and rr*rr >= radius, "outward modulus root")
        mod = n["center_upper"]+(max(abs(h[i]) for i in P)+abs(h[j]))*radius
        mod += (sum((d[i] for i in P), F(0))+abs(d[j]))*rr
        need(n["dual_upper"] == du and n["modulus_upper"] == mod
             and n["upper"] == min(parent["upper"], du, mod), "independent interval upper")
    for t in result["transitions"]:
        need(t["parent"] in active and len(t["children"]) in (1, 2), "transactional parent coverage")
        children = [nodes[i] for i in t["children"]]
        parent = nodes[t["parent"]]
        need(all(n["parent"] == parent["id"] for n in children)
             and children[0]["a"] == parent["a"] and children[-1]["b"] == parent["b"]
             and (len(children) == 1 or children[0]["b"] == children[1]["a"]), "complete child partition")
        active.remove(parent["id"]); active.update(t["children"])
    need(active == set(result["active_node_ids"]), "final active cover")
    if P and R:
        for j in J:
            parts = sorted((nodes[i] for i in active if nodes[i]["j"] == j), key=lambda n: n["a"])
            need(parts and parts[0]["a"] == 0 and parts[-1]["b"] == R
                 and all(x["b"] == y["a"] for x, y in zip(parts, parts[1:])), "whole signed branch")
    need(upper == max([pure_bound]+[nodes[i]["upper"] for i in active]), "global coverage upper")
    return {"analytic_optimum": [vl, vu], "selected_value": [ql, qu],
            "tolerance_met": result["tolerance_met"], "valid_interval": True}

def analytic_identity():
    # For t=sqrt(q_negative), P(t)=(496+120t-475t^2)/480.
    # P^2-(1-t^2)=(5t-4)^2*(9025t^2+9880t+976)/480^2.
    a, b = [16, -40, 25], [976, 9880, 9025]
    product = [sum(a[i]*b[k-i] for i in range(3) if 0 <= k-i < 3) for k in range(5)]
    need(product == [15616, 119040, -226400, -114000, 225625], "independent polynomial factor")
    need(all(x > 0 for x in b) and 496 > 0 and 496+120-475 > 0, "polynomial sign on unit interval")
    value = F(3, 5)+F(95, 96)*F(16, 25)-F(1, 4)*F(4, 5)
    need(value == F(31, 30), "independent attained rational optimum")
    return {"factor_coefficients": [a, b], "expanded": product,
            "known_q": [F(9, 25), F(16, 25)], "known_optimum": value}

def rejections(module):
    base = CASES[3]
    changes = [
        ("empty_h", "h", [], "dimension"),
        ("fifth_h", "h", [[0, 1]]*5, "dimension"),
        ("short_d", "d", [[1, 1]], "dimension"),
        ("bool", "h", [[True, 1]]+[[0, 1]]*3, "rational_integer"),
        ("float", "h", [[0.0, 1]]+[[0, 1]]*3, "rational_integer"),
        ("zero_den", "R", [1, 0], "rational_input_bound"),
        ("negative_den", "R", [1, -1], "rational_input_bound"),
        ("large_den", "R", [1, 65537], "rational_input_bound"),
        ("large_num", "h", [[1048577, 1]]+[[0, 1]]*3, "rational_input_bound"),
        ("negative_R", "R", [-1, 1], "coefficient_or_R_bound"),
        ("large_d", "d", [[33, 1]]+[[0, 1]]*3, "coefficient_or_R_bound"),
        ("zero_tol", "tol", [0, 1], "tolerance_bound"),
    ]
    rows = []
    for name, field, v, expected in changes:
        spec = json.loads(json.dumps(base)); spec[field] = v
        try: module["problem"](spec)
        except module["DomainError"] as exc:
            need(str(exc) == expected, "exact rejection "+name)
            rows.append({"case": name, "input": spec, "reason": str(exc)})
        else: raise RuntimeError("invalid accepted: "+name)
    put("rejections.json", {"rows": rows})
    REPORT["domain_rejections"] = len(rows)

def prepare():
    global CREATED
    need(sys.platform == "linux" and sys.implementation.name == "cpython"
         and sys.version_info[:3] == (3, 13, 18) and platform.machine() == "x86_64"
         and sys.executable == "/usr/bin/python3", "observed Colab Python identity")
    need(len(sys.argv) == 1, "normal code-file invocation without payload arguments")
    worker, wi = source(SCRIPT, None)
    core = CORE_TEXT.encode("utf-8")
    need(len(core) == 12165 and hashlib.sha256(core).hexdigest() == CORE_SHA, "exact embedded core")
    ci = {"bytes": len(core), "sha256": CORE_SHA,
          "git_blob": "2d180d2f3032281810221295b3285bc8dba32a6a", "embedded": True}
    prior = {}
    desired = (("RLIMIT_AS", (256 << 20, 256 << 20)),
               ("RLIMIT_FSIZE", (CAP, CAP)), ("RLIMIT_CORE", (0, 0)),
               ("RLIMIT_CPU", (55, 56)))
    for name, limits in desired:
        key = getattr(resource, name); prior[name] = resource.getrlimit(key)
        need(all(v == resource.RLIM_INFINITY or v >= cap for v, cap in zip(prior[name], limits)),
             "inherited limit " + name)
        resource.setrlimit(key, limits)
    allowed = sorted(os.sched_getaffinity(0)); nice_before = os.getpriority(os.PRIO_PROCESS, 0)
    need(allowed, "nonempty permitted affinity")
    if nice_before < 5: os.nice(5 - nice_before)
    os.sched_setaffinity(0, {allowed[0]})
    need(os.getpriority(os.PRIO_PROCESS, 0) >= 5
         and os.sched_getaffinity(0) == {allowed[0]}, "local CPU/nice restriction")
    need(BASE.is_absolute() and BASE.resolve() == BASE and BASE.is_dir(), "normal working directory")
    os.mkdir(OUT, 0o700); CREATED = True
    REPORT.update(python=sys.version, executable=sys.executable, source=wi, core=ci,
                  source_path=str(SCRIPT), affinity=sorted(os.sched_getaffinity(0)),
                  nice_before=nice_before, nice_after=os.getpriority(os.PRIO_PROCESS, 0),
                  inherited_rlimits=prior,
                  rlimits={k: resource.getrlimit(getattr(resource, k)) for k in prior},
                  output=str(OUT), normal_outer_timeout_seconds=60,
                  process_virtual_address_limit_bytes=256 << 20,
                  process_cpu_limit_seconds=[55, 56], cpu_quota_or_physical_reservation_proven=False)
    put("sources.json", {"worker": worker.decode("utf-8"), "core": core.decode("utf-8"),
                         "worker_identity": wi, "core_identity": ci})
    put("cases.json", {"normal": CASES, "budget_tail": TAIL, "sampling": False})
    module = {"__name__": "frozen_continuous_core", "__file__": str(CORE)}
    exec(compile(core, str(CORE), "exec"), module)
    return module

def inventory():
    entries = []
    for name in sorted(FILES):
        fd = os.open(OUT/name, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            a = os.fstat(fd); raw = os.read(fd, a.st_size+1)
            need((a.st_dev, a.st_ino, a.st_size) == FILES[name] and len(raw) == a.st_size
                 and version(a) == version(os.fstat(fd)), "retained file identity")
        finally: os.close(fd)
        entries.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                        "version": version(a)})
    return entries

def run():
    module = prepare()
    proof = analytic_identity(); put("analytic_reference.json", proof)
    rejections(module)
    budget = module["Budget"](START + 45)
    for index, spec in enumerate(CASES + [TAIL]):
        filename = "case_%02d.candidate.json" % index
        REPORT["active"] = {"name": spec["name"], "candidate_file": filename, "phase": "solve"}
        if spec is TAIL:
            budget.deadline = min(budget.deadline, time.monotonic())
            before = budget.state()
        result = module["solve"](spec, budget)
        put(filename, {"input": spec, "result": result})
        REPORT["active"]["phase"] = "independent_validation"
        checked = verify(spec, result)
        if spec is TAIL:
            need(result["stop_reason"] == "shared_deadline" and not result["tolerance_met"]
                 and budget.work == before["work"] and budget.iterations == before["iterations"],
                 "expired budget returns valid unfinished enclosure without refinement")
        put("case_%02d.check.json" % index, checked)
        REPORT["cases"].append({"name": spec["name"], "file": filename,
                                "stop_reason": result["stop_reason"],
                                "tolerance_met": result["tolerance_met"],
                                "valid_interval": checked["valid_interval"]})
        REPORT["active"] = None
    need(len(REPORT["cases"]) == 9 and REPORT["domain_rejections"] == 12
         and budget.cases == 9 and budget.work <= module["MAX_WORK"]
         and budget.iterations <= module["MAX_ITERS"] and budget.nodes <= module["MAX_NEW_NODES"],
         "complete finite workload")
    need(REF_ROOTS <= 700, "independent reference work bound")
    source(SCRIPT, REPORT["source"]["sha256"])
    need(hashlib.sha256(CORE_TEXT.encode("utf-8")).hexdigest() == CORE_SHA, "embedded core unchanged")
    REPORT.update(budget=budget.state(), independent_root_calls=REF_ROOTS,
                  normal_tolerances_met=all(x["tolerance_met"] for x in REPORT["cases"][:-1]),
                  interval_validation_passed=True, passed=True)

def main():
    try:
        run()
    except BaseException as exc:
        REPORT["passed"] = False
        REPORT["error"] = {"type": type(exc).__name__, "message": str(exc)[:4096],
                           "traceback": traceback.format_exc()[:16000]}
    try:
        if CREATED:
            put("manifest.json", {"members": inventory(), "excludes": ["manifest.json", "report.json"]}, final=True)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        REPORT["cost"] = {"cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
            "cpu_total_seconds": usage.ru_utime + usage.ru_stime, "maxrss_bytes": usage.ru_maxrss*1024,
            "wall_from_worker_clock_seconds": time.monotonic()-START,
            "scope": "pre-final-report snapshot; full terminal cost belongs to normal H"}
        REPORT["finished_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        REPORT["bytes_before_report"] = TOTAL
        if CREATED: put("report.json", REPORT, final=True)
        print(encode({"passed": REPORT["passed"], "files": len(FILES), "bytes": TOTAL,
                      "error": REPORT["error"] if not CREATED else None}).decode("ascii"), end="")
        return 0 if REPORT["passed"] and CREATED else 1
    except BaseException as exc:
        print(encode({"passed": False, "original_error": REPORT["error"],
                      "publication_error": type(exc).__name__+": "+str(exc)[:4096]}).decode("ascii"), end="")
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
