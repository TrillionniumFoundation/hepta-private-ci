"""Supplementary interval and pairwise ranking examples, separate from the frozen checks."""
import json
from pathlib import Path
from verify import HERE, Model, base_u, digest, dot, fmt, m, mp, one, sub, zero


def interval(model, v, lo, hi, u):
    """Compare the clipped primal expression with direct integration of the violated cuts."""
    c = model.c_of(v)
    y = min(max(v, lo), hi)
    a = model.head(v, u)
    loss, grad = model.direct(a, y, c)
    def integrand(z):
        t = model.v_of(z)
        signed = model.residual(a, z)
        density = -model.o.rho(z)*model.Q(z)/(model.o.gamma*model.dk)
        if not 0 < t < 1:
            raise ArithmeticError("example evaluation crossed endpoint")
        return abs(signed)*(-density)
    area = zero if y == v else mp.quad(integrand, sorted((c, model.c_of(y))))
    good = abs(area-loss) < m("1e-45") and abs(grad[0]-(v-y)) < m("1e-45")
    return {"root": fmt(v), "interval": [fmt(lo), fmt(hi)], "clip": fmt(y),
            "loss": fmt(loss), "integrated_hinge": fmt(area), "error": fmt(abs(area-loss)),
            "pass": bool(good)}


def ranking(model):
    f = model.f
    du = (m("0.125"), zero)
    shift = m("0.01")
    pairs = []
    for t, direction in ((m("0.2"), 1), (m("0.8"), -1)):
        a, *u = model.head(t, tuple(x+direction*d for x, d in zip(base_u, du, strict=True)))
        pairs.append(((a+shift, *u), model.head(t, base_u)))
    def midpoint(left, right):
        return tuple((a+b)/2 for a, b in zip(left, right, strict=True))
    pairs.append(tuple(midpoint(left, right) for left, right in zip(*pairs, strict=True)))
    rows = []
    for name, pair in zip(("low", "high", "midpoint"), pairs, strict=True):
        roots = []
        for a, *u in pair:
            record = f.solve_record([1.0], float(model.x), [float(a)],
                                    f.materialize_gains(list(map(float, u))))
            if not record["root_converged"] or record["root_residual_normalized"] > 1e-12:
                raise ArithmeticError("failed scalar solve")
            roots.append((record["returned_cost"]-f.cost_low)/f.delta_cost)
        gap = roots[0]-roots[1]
        rows.append({"case": name, "heads": [list(map(fmt, h)) for h in pair],
                     "roots64": roots, "gap": gap,
                     "pass": bool(gap < -1e-4 if name == "midpoint" else gap > 1e-4)})
    identity = shift-dot(du, sub(model.B(model.c_of(m("0.2"))), model.B(model.c_of(m("0.8")))))/2
    if abs(identity-(pairs[-1][0][0]-pairs[-1][1][0])) > m("1e-45") or not identity < 0:
        raise ArithmeticError("midpoint identity")
    return rows


def binary_population(model, l, h, p):
    # Marginal derivative in the location parameter at an interior optimum.
    v = l+(h-l)*p
    head = model.head(v, base_u)
    c = model.c_of(v)
    g0 = model.direct(head, l, c)[1]
    g1 = model.direct(head, h, c)[1]
    expected = [(1-p)*a+p*b for a, b in zip(g0, g1, strict=True)]
    return {"p": fmt(p), "l": fmt(l), "h": fmt(h), "optimal_root": fmt(v),
            "conditional_gradient": list(map(fmt, expected)),
            "pass": bool(abs(expected[0]) < m("1e-45") and expected[1] > 0 > expected[2])}


if __name__ == "__main__":
    model = Model()
    examples = [(v, lo, hi) for v in ("0.1","0.5","0.9")
                for lo, hi in (("0","0.2"), ("0.3","0.7"), ("0.8","1"))]
    cuts = [interval(model, m(v), m(lo), m(hi), base_u) for v, lo, hi in examples]
    population = [binary_population(model, m("0.2"), m("0.8"), m(p))
                  for p in ("0.1", "0.5", "0.8")]
    ranks = ranking(model)
    good = all(row["pass"] for row in cuts+population+ranks)
    report = {"schema": "hepta.hcsn.task_label_interval_supplement.v1",
              "base_script_sha256": digest(HERE/"verify.py"),
              "supplement_sha256": digest(Path(__file__)),
              "interval": cuts, "population": population, "pairwise_ranking": ranks, "pass": good}
    print(json.dumps(report, indent=2, allow_nan=False))
    if not good:
        raise SystemExit(1)
