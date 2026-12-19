"""Bounded exact-rational continuous signed square-root inner solver; no I/O."""
from fractions import Fraction as F
from math import isqrt
import re
import time

BITS, ROOT_BITS = 1024, 48
MAX_WORK, MAX_ITERS, MAX_NEW_NODES = 200000, 8192, 160
MAX_WATER, MAX_BRACKET, MAX_DEPTH, MAX_CASE_NODES = 40, 32, 20, 32

class Limit(RuntimeError):
    pass

class DomainError(ValueError):
    pass

class Budget:
    def __init__(self, deadline):
        self.deadline = deadline
        self.work = self.iterations = self.nodes = self.cases = 0
        self.sqrt_calls = self.max_bits = self.local_water_caps = 0
        self.kind_counts = {}
    def tick(self, kind):
        if time.monotonic() >= self.deadline:
            raise Limit("shared_deadline")
        if self.work >= MAX_WORK:
            raise Limit("shared_work")
        if kind == "iteration" and self.iterations >= MAX_ITERS:
            raise Limit("shared_iterations")
        if kind == "node" and self.nodes >= MAX_NEW_NODES:
            raise Limit("shared_new_nodes")
        self.work += 1
        self.kind_counts[kind] = self.kind_counts.get(kind, 0) + 1
        if kind == "iteration": self.iterations += 1
        if kind == "node": self.nodes += 1
        if kind == "sqrt": self.sqrt_calls += 1
    def state(self):
        return {"work": self.work, "iterations": self.iterations,
                "new_node_attempts": self.nodes, "cases": self.cases,
                "sqrt_calls": self.sqrt_calls, "max_attempted_fraction_bits": self.max_bits,
                "local_water_caps": self.local_water_caps,
                "kind_counts": dict(self.kind_counts)}

def rat(value, max_den=1 << 16):
    if type(value) not in (list, tuple) or len(value) != 2:
        raise DomainError("rational_pair")
    n, d = value
    if type(n) is not int or type(d) is not int:
        raise DomainError("rational_integer")
    if abs(n) > (1 << 20) or not 1 <= d <= max_den:
        raise DomainError("rational_input_bound")
    return F(n, d)

def problem(spec):
    if type(spec) is not dict or set(spec) != {"name", "h", "d", "R", "tol"}:
        raise DomainError("problem_fields")
    if type(spec["name"]) is not str or not re.fullmatch("[a-z0-9_]{1,48}", spec["name"]):
        raise DomainError("name")
    if type(spec["h"]) is not list or type(spec["d"]) is not list:
        raise DomainError("coefficient_lists")
    if not 1 <= len(spec["h"]) <= 4 or len(spec["h"]) != len(spec["d"]):
        raise DomainError("dimension")
    h, d = [rat(x) for x in spec["h"]], [rat(x) for x in spec["d"]]
    R, tol = rat(spec["R"]), rat(spec["tol"], 1 << 20)
    if any(abs(x) > 32 for x in h + d) or not 0 <= R <= 4:
        raise DomainError("coefficient_or_R_bound")
    if not F(1, 1 << 20) <= tol <= 1:
        raise DomainError("tolerance_bound")
    return h, d, R, tol

def bounded(x, b):
    size = max(x.numerator.bit_length(), x.denominator.bit_length())
    b.max_bits = max(b.max_bits, size)
    if size > BITS:
        raise Limit("rational_bit_limit")
    return x

def op(b, sign, x, y):
    b.tick("rational")
    if sign == "+": out = x + y
    elif sign == "-": out = x - y
    elif sign == "*": out = x * y
    elif sign == "/" and y != 0: out = x / y
    else: raise ArithmeticError("invalid rational operation")
    return bounded(out, b)

def total(b, values):
    out = F(0)
    for v in values: out = op(b, "+", out, v)
    return out

def root(x, b):
    b.tick("sqrt")
    if x < 0: raise ArithmeticError("negative radicand")
    bounded(x, b)
    scale = 1 << ROOT_BITS
    n = (x.numerator << (2 * ROOT_BITS)) // x.denominator
    k = isqrt(n)
    exact = k * k * x.denominator == (x.numerator << (2 * ROOT_BITS))
    lo, hi = F(k, scale), F(k if exact else k + 1, scale)
    if not (lo * lo <= x <= hi * hi):
        raise ArithmeticError("directed square root")
    return bounded(lo, b), bounded(hi, b)

def value(h, d, q, b):
    low = high = F(0)
    for hi, di, qi in zip(h, d, q):
        lo, up = root(qi, b)
        lin = op(b, "*", hi, qi)
        a, z = (lo, up) if di >= 0 else (up, lo)
        low = op(b, "+", low, op(b, "+", lin, op(b, "*", di, a)))
        high = op(b, "+", high, op(b, "+", lin, op(b, "*", di, z)))
    return low, high

def dual_data(h, d, P, nu, b):
    a, terms = [], []
    for i in P:
        gap = op(b, "-", nu, h[i])
        if gap <= 0: raise ArithmeticError("dual domain")
        c = op(b, "/", op(b, "*", d[i], d[i]), op(b, "*", F(4), gap))
        terms.append(c)
        a.append(op(b, "/", c, gap))
    return a, total(b, a), total(b, terms)

def positive(h, d, P, s, tol, b):
    zero = [F(0)] * len(h)
    if s == 0:
        return {"q": zero, "low": F(0), "upper": F(0), "nu": None, "C": None}
    if not P: raise ArithmeticError("empty positive budget")
    H, step = max(h[i] for i in P), F(1)
    for _ in range(MAX_BRACKET):
        b.tick("iteration")
        nu = op(b, "+", H, step)
        a, A, C = dual_data(h, d, P, nu, b)
        if A <= s: break
        step = op(b, "*", step, F(2))
    else:
        raise Limit("positive_bracket_limit")
    left, right, best = H, nu, None
    for k in range(MAX_WATER):
        b.tick("iteration")
        if k:
            nu = op(b, "/", op(b, "+", left, right), F(2))
            a, A, C = dual_data(h, d, P, nu, b)
        q = list(zero)
        for i, ai in zip(P, a):
            q[i] = op(b, "*", s, op(b, "/", ai, A))
        low, _ = value(h, d, q, b)
        upper = op(b, "+", op(b, "*", nu, s), C)
        if best is None:
            best = {"q": q, "low": low, "upper": upper, "nu": nu, "C": C}
        else:
            if low > best["low"]: best.update(q=q, low=low)
            if upper < best["upper"]: best.update(upper=upper, nu=nu, C=C)
        if best["low"] > best["upper"]: raise ArithmeticError("positive interval")
        if best["upper"] - best["low"] <= tol or A == s:
            return best
        if A > s: left = nu
        else: right = nu
    b.local_water_caps += 1
    return best

def point(h, d, P, R, j, x, tol, b):
    pos = positive(h, d, P, op(b, "-", R, x), tol, b)
    q = list(pos["q"])
    if j is not None: q[j] = x
    low, evaluated_upper = value(h, d, q, b)
    if j is None:
        upper = pos["upper"]
    else:
        one = [F(0)] * len(h)
        one[j] = x
        _, f_upper = value(h, d, one, b)
        upper = op(b, "+", pos["upper"], f_upper)
    return {"q": q, "low": low, "upper": upper, "evaluated_upper": evaluated_upper,
            "nu": pos["nu"], "C": pos["C"]}

def leaf(h, d, P, R, tol, j, a, z, depth, parent, cap, ident, b):
    b.tick("node")
    center = op(b, "/", op(b, "+", a, z), F(2))
    radius = op(b, "/", op(b, "-", z, a), F(2))
    p = point(h, d, P, R, j, center, tol, b)
    endpoint = []
    for x in (a, z):
        q = [F(0)] * len(h); q[j] = x
        endpoint.append(value(h, d, q, b)[1])
    nu, C = p["nu"], p["C"]
    dual = max(op(b, "+", op(b, "+", op(b, "*", nu, op(b, "-", R, x)), C), u)
               for x, u in zip((a, z), endpoint))
    Lcoef = op(b, "+", max(abs(h[i]) for i in P), abs(h[j]))
    Kcoef = op(b, "+", total(b, (d[i] for i in P)), abs(d[j]))
    sqrt_radius_upper = root(radius, b)[1]
    modulus = op(b, "+", p["upper"],
                 op(b, "+", op(b, "*", Lcoef, radius),
                    op(b, "*", Kcoef, sqrt_radius_upper)))
    node = {"id": ident, "parent": parent, "j": j, "a": a, "b": z, "depth": depth,
            "upper": min(cap, dual, modulus), "method": "dual_chord_modulus_parent",
            "nu": nu, "C": C, "endpoint_f_upper": endpoint, "center_upper": p["upper"],
            "radius_root_upper": sqrt_radius_upper, "dual_upper": dual, "modulus_upper": modulus}
    return node, p

def solve(spec, budget):
    h, d, R, tol = problem(spec)
    if budget.cases >= 16: raise DomainError("shared_case_limit")
    budget.cases += 1
    m, P, J = len(h), [i for i, x in enumerate(d) if x > 0], [i for i, x in enumerate(d) if x <= 0]
    q0 = [F(0)] * m; q0[0] = R
    # Fixed O(m) fallback: input arithmetic < 160 bits; no root/iteration is needed.
    low = h[0] * R + min(F(0), d[0]) * (R + 1)
    coarse = R * max(h) + (R + 1) * sum((max(F(0), x) for x in d), F(0))
    if R == 0: low = coarse = F(0)
    chosen, pure_upper, nodes, active, vertices = q0, coarse, [], [], []
    initial = {"lower": low, "upper": coarse, "q": list(q0),
               "root_bound": "0 <= sqrt(R) <= R+1; R=0 handled exactly"}
    pure = None
    transitions = []
    before = budget.state()

    def upper_now():
        return max([pure_upper] + [nodes[i]["upper"] for i in active])
    def update(p):
        nonlocal low, chosen
        if p["low"] > low:
            low, chosen = p["low"], list(p["q"])
    def finish(reason):
        upper = upper_now()
        if low > upper or any(x < 0 for x in chosen) or sum(chosen, F(0)) != R:
            raise ArithmeticError("retained enclosure or feasible allocation")
        return {"name": spec["name"], "P": P, "J": J, "R": R, "tolerance": tol,
                "lower": low, "upper": upper, "gap": upper - low, "q": chosen,
                "pure_cover_upper": pure_upper,
                "tolerance_met": upper - low <= tol, "stop_reason": reason,
                "initial": initial, "vertices": vertices, "pure_positive": pure,
                "nodes": nodes, "active_node_ids": list(active), "transitions": transitions,
                "budget_before": before, "budget_after": budget.state(),
                "gradient_claim": False, "global_NDU_or_model_claim": False}

    if R == 0: return finish("zero_budget_exact")
    if P:
        for j in J:
            ident = len(nodes)
            nodes.append({"id": ident, "parent": None, "j": j, "a": F(0), "b": R,
                          "depth": 0, "upper": coarse, "method": "bootstrap_global_bound"})
            active.append(ident)
    try:
        for i in range(m):
            vq = [F(0)] * m; vq[i] = R
            vlow, vup = value(h, d, vq, budget)
            vertices.append({"channel": i, "low": vlow, "upper": vup})
            update({"low": vlow, "q": vq})
        if not P:
            pure_upper = max(v["upper"] for v in vertices)
            return finish("all_nonpositive_vertices")
        inner_tol = op(budget, "/", tol, F(16))
        pure = point(h, d, P, R, None, F(0), inner_tol, budget)
        pure_upper = min(coarse, pure["upper"])
        update(pure)
        while upper_now() - low > tol:
            budget.tick("iteration")
            if not active or pure_upper >= max(nodes[i]["upper"] for i in active):
                return finish("positive_local_limit")
            current_id = max(active, key=lambda i: (nodes[i]["upper"], -i))
            current = nodes[current_id]
            a, z, j, depth = current["a"], current["b"], current["j"], current["depth"]
            if current["method"] == "bootstrap_global_bound":
                count = 1
                intervals = [(a, z, depth)]
            else:
                if depth >= MAX_DEPTH: return finish("interval_depth_limit")
                middle = op(budget, "/", op(budget, "+", a, z), F(2))
                count = 2
                intervals = [(a, middle, depth + 1), (middle, z, depth + 1)]
            if len(nodes) + count > MAX_CASE_NODES:
                return finish("case_node_limit")
            replacements, points = [], []
            for x, y, dep in intervals:
                n, p = leaf(h, d, P, R, inner_tol, j, x, y, dep, current_id,
                            current["upper"], len(nodes) + len(replacements), budget)
                replacements.append(n); points.append(p)
            # Commit only after every child is fully constructed; exceptions retain parent coverage.
            active.remove(current_id)
            for n, p in zip(replacements, points):
                nodes.append(n); active.append(n["id"]); update(p)
            transitions.append({"parent": current_id, "children": [n["id"] for n in replacements],
                                "lower": low, "upper": upper_now()})
        return finish("requested_tolerance")
    except Limit as exc:
        return finish(str(exc))
