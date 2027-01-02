"""Local deterministic numerical checks. See PROTOCOL.md and THEORY.md."""
from __future__ import annotations

import argparse
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INPUT = "hx_direct_gain_edit/SOURCE_MANIFEST.json"
PIN = "2ac11115442042969941212357cba069881ee84e843e67900b56cd7db51841c5"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify_inputs():
    if digest(ROOT / INPUT) != PIN:
        raise ValueError("unexpected direct-edit manifest")
    manifest = json.loads((ROOT / INPUT).read_text())["source_sha256"]
    if len(manifest) != 30:
        raise ValueError("unexpected manifest size")
    for name, expected in manifest.items():
        if digest(ROOT / name) != expected:
            raise ValueError(f"input mismatch for {name}")


verify_inputs()
sys.path.insert(0, str(ROOT))
import mpmath as mp
import numpy as np
import scipy
from hx_direct_gain_edit.feedback import FixedFeedback
from hx_cost_boundary.oracle import CostOracle


mp.mp.dps = 80
m = mp.mpf
zero = m(0)
one = m(1)
half = m("0.5")
step = m("1e-12")
base_u = (m("0.25"), m("0.25"))


def fmt(v):
    return mp.nstr(v, 24)


def dot(a, b):
    return mp.fdot(a, b)


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b, strict=True))


def entropy(v):
    return v*mp.log(v)+(1-v)*mp.log1p(-v) if 0 < v < 1 else zero


def logit(v):
    return mp.log(v)-mp.log1p(-v)


class Model:
    def __init__(self):
        self.f = f = FixedFeedback(json.loads((ROOT / "hx_cost_boundary/cases.json").read_text()),
                                  json.loads((ROOT / "hx_direct_gain_edit/ROSTER.json").read_text()))
        self.o = o = CostOracle(f.parameters, reset_gap=f.config["reset_gap"],
                                delay=f.config["delay"], span=f.config["span"])
        self.x = m(0.08)
        self.ex = o.extension(self.x)
        self.kl, self.dk = m(f.cost_low), m(f.delta_cost)
        self.q = m(f.bounds["q_bar"])
        self.ae, self.an = (4*m(f.q_max)/(self.dk*m(f.bounds[name]))
                            for name in ("N_max", "M_N"))
        g, e, D, b = o.gamma, o.eta, o.positive, o.b
        t, t_x = o.s*mp.exp(-g*o.a), mp.exp(-g*self.x)
        self.k_terms = [(1, -b*(1+g)/g), (e, -D*(e+g)/g),
                        (1+g, t*b/g), (e+g, t*e*D/g)]
        self.u_terms = [(0, self.ex-t_x*o.negative), (1+g, t_x*b/g), (e+g, t_x*e*D/g)]
        self.c0 = self.c_of(zero)

    @lru_cache(None)
    def c_of(self, v):
        return self.o.solve(self.kl+self.dk*v, "stationary", guess=-0.01)

    def v_of(self, c):
        return (self.o.cost(c, "stationary")-self.kl)/self.dk

    def un(self, c):
        o = self.o
        U = self.ex+o.derivative(c)/o.gamma*mp.exp(-o.gamma*(self.x-c))
        return U, o.risk(c, self.x, "stationary")

    def B(self, c):
        U, N = self.un(c)
        return (self.ae*U, -self.an*N)

    def Q(self, c):
        o = self.o
        return ((1+o.gamma)*o.b*mp.exp(c)
                +o.eta*(o.eta+o.gamma)*o.positive*mp.exp(o.eta*c))

    def dB(self, c):
        N = self.un(c)[1]
        n_k = -self.o.gamma**2*N/(self.o.rho(c)**2*self.Q(c))
        return -self.ae*self.dk*N, -self.an*self.dk*n_k

    @lru_cache(None)
    def psi(self, c):
        c0 = self.c0
        area = mp.fsum(d*k*j/(i+j)*mp.exp((i+j)*c0)*mp.expm1((i+j)*(c-c0))
                       for i, d in self.u_terms for j, k in self.k_terms)
        return self.ae*area/self.dk, self.an*(self.un(c)[0]-self.un(c0)[0])/self.dk

    def integrate(self, c, ix):
        def integrand(z):
            q = self.o.derivative(z)
            e2 = (self.o.b*mp.exp(z)+self.o.negative*self.o.gamma**2*mp.exp(-self.o.gamma*z)
                  +self.o.positive*self.o.eta**2*mp.exp(self.o.eta*z))
            dK = -q-e2*self.o.rho(z)/self.o.gamma+q*(1-self.o.rho(z))
            return self.B(z)[ix]*dK/self.dk
        return mp.quad(integrand, [self.c0, c])

    def head(self, v, u, offset=zero):
        return (logit(v)-dot(u, self.B(self.c_of(v)))+offset, *u)

    def direct(self, head, y, c):
        v = self.v_of(c)
        if not 0 < v < 1:
            raise ArithmeticError("root outside normalized range")
        diff = sub(self.psi(c), self.psi(self.c_of(y)))
        grad = (v-y, *diff)
        val = entropy(y)-entropy(v)+dot(head, grad)
        return val, grad

    def residual(self, head, c, offset=zero):
        return logit(self.v_of(c))-head[0]-dot(head[1:], self.B(c))+offset

    def forward(self, theta, labels, init, simplex):
        heads = [theta[i:i+3] for i in range(0, len(theta), 3)]
        if simplex:
            def kkt(*values):
                cs, offset = values[:-1], values[-1]
                rows = [self.residual(h, c, offset) for h, c in zip(heads, cs, strict=True)]
                return (*rows, mp.fsum(self.v_of(c) for c in cs)-1)
            ans = tuple(mp.findroot(kkt, init, tol=m("1e-60")))
            cs = ans[:-1]
            err = max(abs(v) for v in kkt(*ans))
        else:
            cs = (mp.findroot(lambda c: self.residual(heads[0], c),
                              (init[0]-m("1e-6"), init[0]+m("1e-6")), tol=m("1e-60")),)
            err = abs(self.residual(heads[0], cs[0]))
        if err > m("1e-45"):
            raise ArithmeticError("stationarity residual")
        loss, grad = zero, []
        for head, y, c in zip(heads, labels, cs, strict=True):
            value, row = self.direct(head, y, c)
            loss += value
            grad.extend(row)
        return loss, grad, cs, err

    def derivatives(self, targets, labels, simplex=False):
        offset = m("0.4") if simplex else zero
        theta = [z for t in targets for z in self.head(t, base_u, offset)]
        init = [self.c_of(t) for t in targets]+([offset] if simplex else [])
        value, grad, cs, kkt = self.forward(theta, labels, init, simplex)
        vs = [self.v_of(c) for c in cs]
        if max(abs(a-b) for a, b in zip(vs, targets, strict=True)) > m("1e-45"):
            raise ArithmeticError("constructed root not recovered")
        D = [(one, *self.B(c)) for c in cs]
        R = [1/(1/(v*(1-v))-dot(base_u, self.dB(c))) for v, c in zip(vs, cs, strict=True)]
        first, second = zero, zero
        for i in range(len(theta)):
            def shifted(delta):
                trial = theta.copy()
                trial[i] += delta
                return self.forward(trial, labels, init, simplex)
            plus, minus = shifted(step), shifted(-step)
            first = max(first, abs((plus[0]-minus[0])/(2*step)-grad[i]))
            kkt = max(kkt, plus[3], minus[3])
            for j in range(len(theta)):
                a, b = i//3, j//3
                coef = (R[a] if a == b else zero) - (R[a]*R[b]/sum(R) if simplex else zero)
                expected = D[a][i%3]*coef*D[b][j%3]
                second = max(second, abs((plus[1][j]-minus[1][j])/(2*step)-expected))
        kl = mp.fsum(entropy(y)-entropy(v)-logit(v)*(y-v)
                     for v, y in zip(vs, labels, strict=True))
        ratio = value/kl
        centered = []
        chord = self.psi(self.c_of(one))
        for i in range(len(targets)):
            centered.append([grad[3*i+1+k]-grad[3*i]*chord[k] for k in range(2)])
        good = (max(first, second) < m("1e-18") and 1-self.q <= ratio <= 1+self.q
                and all(e > 0 > n for e, n in centered))
        return {"roots": list(map(fmt, vs)), "labels": list(map(fmt, labels)),
                "simplex": simplex, "loss": fmt(value), "ratio_to_sum_binary_kl": fmt(ratio),
                "max_gradient_error": fmt(first), "max_hessian_error": fmt(second),
                "max_stationarity_error": fmt(kkt),
                "centered_gain_gradient": [list(map(fmt, row)) for row in centered],
                "pass": bool(good)}, centered

    def ranking(self, roots, gains, mode):
        f = self.f
        cut = self.B(self.c_of(half))
        state = f.cell.stationary(f.cost_low+0.5*f.delta_cost, x=float(self.x))
        rows = []
        for v, u in zip(roots, gains, strict=True):
            a = self.head(v, u)[0]
            score = a+dot(u, cut)
            gg = f.materialize_gains(list(map(float, u)))
            rec = f.solve_record([1.0], float(self.x), [float(a)], gg)
            root64 = (rec["returned_cost"]-f.cost_low)/f.delta_cost
            score64 = float(a)+gg["g_E"]*state["value"]-gg["g_N"]*state["risk"]
            boundary64 = rec["final"]["state"]["solution"]["physical_boundary"]
            good = (rec["root_converged"] and abs(score64-score) < m("1e-10")
                    and abs(root64-v) < m("1e-10") and (v > half) == (score64 > 0))
            rows.append({"a": fmt(a), "u": list(map(fmt, u)), "score": fmt(score),
                         "score64": score64, "root": fmt(v), "root64": root64,
                         "physical_boundary64": boundary64, "pass": bool(good)})
        r, s = rows
        diff = r["score64"]-s["score64"]
        order = (r["physical_boundary64"] > s["physical_boundary64"]
                 and r["root64"] < s["root64"])
        criteria = {"reversed": diff > 0.02 and s["score64"] > 0,
                    "shared": diff < 0 and r["score64"] > 0,
                    "separated": r["score64"] < 0 < s["score64"]}
        return {"case": mode, "rows": rows, "score64_difference": diff,
                "pass": bool(r["pass"] and s["pass"] and order and criteria[mode])}

    def calibration(self):
        p, lam = m("0.8"), m("0.25")
        def grad(v):
            return v-p+lam*self.head(v, base_u)[0]
        v = mp.findroot(grad, (half, p), tol=m("1e-55"))
        residual = abs(grad(v))
        return {"p": fmt(p), "intercept_ridge_lambda": fmt(lam),
                "penalized_derivative_at_true_p": fmt(grad(p)),
                "penalized_root": fmt(v), "stationarity_error": fmt(residual),
                "pass": bool(0 < v < 1 and abs(v-p) > m("0.01") and residual < m("1e-40"))}


def run():
    model = Model()
    primitive, differentials = [], []
    for t in ("0.2", "0.5", "0.6", "0.601", "0.8", "1"):
        c = model.c_of(m(t))
        errors = [abs(model.psi(c)[i]-model.integrate(c, i)) for i in (0, 1)]
        primitive.append({"v": t, "absolute_errors": list(map(fmt, errors)),
                          "pass": bool(max(errors) < m("1e-45"))})
    invariant = zero
    for v in map(m, ("0.2", "0.5", "0.8")):
        centered = []
        for y in (zero, one):
            row, g = model.derivatives([v], [y])
            differentials.append(row)
            centered.append(g[0])
        invariant = max(invariant, *map(abs, sub(*centered)))
    differentials.append(model.derivatives([m("0.2"), m("0.3"), half],
                                           [zero, one, zero], True)[0])
    gains = [(m("0.75"), m("0.125")), (m("0.125"), m("0.125"))]
    roots = (m("0.6"), m("0.601"))
    ranking = [model.ranking(roots, gains, "reversed"),
               model.ranking(roots, [base_u, base_u], "shared"),
               model.ranking((m("0.2"), m("0.8")), gains, "separated")]
    calibration = model.calibration()
    bounds = (model.o.gamma < 3 and model.f.bounds["N_max"] < 5
              and mp.exp(-model.o.gamma*(model.x+m("0.018"))) > m("0.70"))
    good = (all(r["pass"] for r in primitive+differentials+ranking+[calibration])
            and invariant < m("1e-45") and bounds)
    return {"schema": "hepta.hcsn.task_label_math.v1", "input_manifest_sha256": PIN,
            "script_sha256": digest(Path(__file__)), "protocol_sha256": digest(HERE/"PROTOCOL.md"),
            "python": platform.python_version(), "mpmath": mp.__version__, "numpy": np.__version__,
            "scipy": scipy.__version__, "dps": mp.mp.dps, "step": fmt(step),
            "x": fmt(model.x), "cost_low": fmt(model.kl), "cost_range": fmt(model.dk),
            "gamma": fmt(model.o.gamma), "N_max": model.f.bounds["N_max"],
            "q_bound": fmt(model.q), "primitive": primitive, "differentials": differentials,
            "max_centered_difference_across_binary_labels": fmt(invariant), "ranking": ranking,
            "calibration": calibration, "pass": bool(good)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out")
    args = parser.parse_args()
    if args.out and (Path(args.out).name != args.out or (HERE / args.out).exists()):
        raise ValueError("supply an unused local filename")
    report = run()
    encoded = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.out:
        with (HERE / args.out).open("x") as stream:
            stream.write(encoded+"\n")
    else:
        print(encoded)
    if not report["pass"]:
        raise SystemExit(1)
