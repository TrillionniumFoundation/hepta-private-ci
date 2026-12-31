"""Independent root, derivative, LP-support and residual-budget qualification."""
import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import time
import traceback

import numpy as np
from scipy.optimize import brentq, linprog

from .policy_residual import PolicyBatch, Profile, feasible, quantize, support


def independent_value(q, p):
    """Scalar Brent + variance identity; no production projection or root calls."""
    a, b = 1+p.dt*p.discount, p.dt*p.utility_curvature
    inv = lambda rhs: brentq(lambda u: a*u+b*(np.logaddexp(u, -u)-math.log(2))-rhs,
                            -32, 32, xtol=5e-15, rtol=4*np.finfo(float).eps)
    alpha = 51*p.budget/160; output = lambda s: -np.expm1(-alpha*s)/(-np.expm1(-alpha))
    x, late = q[0], q[1:]; d = p.budget*p.service_cost
    stopped = np.array([-np.sum((output(x)-np.eye(4)[j])**2) for j in range(4)])
    continued = np.array([inv(-np.sum((output(x+late[j])-np.eye(4)[j])**2)-d*late[j].sum()) for j in range(4)])
    values = np.concatenate((stopped, continued)); prob = np.repeat([p.deadline_probability/4, (1-p.deadline_probability)/4], 4)
    mean = np.dot(prob, values); norm2 = np.dot(prob, (values-mean)**2)/p.dt
    return inv(mean-d*x.sum()-p.dt*p.risk_weight*norm2/(math.sqrt(1+norm2)+1))


def random_policies(rng, n):
    q = np.empty((n, 5, 4)); q[:, 0] = rng.dirichlet(np.ones(5)*2, n)[:, :4]*.7
    for j in range(4):
        q[:, j+1] = rng.dirichlet(np.ones(5)*2, n)[:, :4]*(1-q[:, 0].sum(axis=1))[:, None]*.8
    return q


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(); args.output_dir.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).parent; started = time.perf_counter()
    report = {"schema": "hepta.policy-residual-qualification.v1", "all_passed": False,
              "source_sha256": {name: hashlib.sha256((source/name).read_bytes()).hexdigest()
                  for name in ("__init__.py", "policy_residual.py", "qualify.py", "THEORY_ZH.md", "PRE_RUN_PROTOCOL.json")},
              "numerical_scope": "Real-arithmetic theory plus finite F64 implementation checks; FD is not a global gradient error bound"}
    try:
        rng = np.random.default_rng(29122901); n = 48
        profiles = [Profile(budget=float(rng.uniform(.25, 2)), deadline_probability=float(rng.uniform(.22, .78)),
                            service_cost=float(rng.uniform(0, .3))) for _ in range(n)]
        model = PolicyBatch(profiles); q = random_policies(rng, n); evaluated = model.evaluate(q)
        scalar = np.array([independent_value(q[i], profiles[i]) for i in range(n)])
        fd = np.zeros_like(q); step = 2e-6
        for i in range(n):
            for row in range(5):
                for column in range(4):
                    plus, minus = q[i].copy(), q[i].copy(); plus[row, column] += step; minus[row, column] -= step
                    fd[i, row, column] = (independent_value(plus, profiles[i])-independent_value(minus, profiles[i]))/(2*step)
        root_error = float(abs(scalar-evaluated["value"]).max()); gradient_error = float(abs(fd-evaluated["gradient"]).max())
        assert root_error < 2e-12 and gradient_error < 2e-8
        a_ub = np.zeros((4, 20)); a_ub[:, :4] = 1
        for j in range(4):
            a_ub[j, 4+4*j:8+4*j] = 1
        random_gradients = rng.normal(size=(96, 5, 4))
        gradients = np.concatenate((random_gradients, evaluated["gradient"]))
        support_values, vertices = support(gradients); lp_values = []
        for grad in gradients:
            lp = linprog(-grad.ravel(), A_ub=a_ub, b_ub=np.ones(4), bounds=(0, None), method="highs")
            assert lp.success; lp_values.append(-lp.fun)
        lp_error = float(abs(support_values-lp_values).max())
        vertex_error = float(abs(np.sum(vertices*gradients, axis=(1, 2))-support_values).max())
        assert feasible(vertices) and max(lp_error, vertex_error) < 2e-12
        other = random_policies(rng, n); other_result = model.evaluate(other)
        linear_upper = evaluated["value"]+np.sum(evaluated["gradient"]*(other-q), axis=(1, 2))
        mix = model.evaluate(.37*q+.63*other)
        tangent_slack = linear_upper-other_result["value"]
        mixture_slack = mix["value"]-.37*evaluated["value"]-.63*other_result["value"]
        assert min(tangent_slack.min(), mixture_slack.min()) >= -2e-12
        coarse = model.evaluate(q, tolerance=1e-4)
        value_diff = abs(coarse["value"]-evaluated["value"])
        grad_diff = abs(coarse["gradient"]-evaluated["gradient"]).max(axis=(1, 2))
        assert np.all(value_diff <= coarse["root_value_budget"]+2e-12)
        assert np.all(grad_diff <= coarse["root_gradient_budget"]+2e-12)
        assert float(value_diff.max()) > 1e-7 and float(grad_diff.max()) > 1e-7
        counts = []
        for i in range(n):
            for units in (1, 4, 12, 24):
                rounded, early, final = quantize(q[i], units)
                assert (final >= early).all() and (final.sum(axis=1) <= units).all() and feasible(rounded)
                counts.append(np.concatenate((early, final.ravel())))
        report.update({"all_passed": True, "profiles": [asdict(p) for p in profiles],
            "scalar_brent_values": n, "max_independent_value_error": root_error,
            "finite_difference_coordinates": n*20, "max_gradient_error": gradient_error,
            "independent_linear_programs": len(gradients), "max_support_error": lp_error,
            "max_vertex_error": vertex_error, "minimum_tangent_slack": float(tangent_slack.min()),
            "minimum_mixture_slack": float(mixture_slack.min()), "quantized_policies": len(counts),
            "coarse_root_max_value_error": float(value_diff.max()), "coarse_root_max_gradient_error": float(grad_diff.max()),
            "coarse_root_max_value_budget": float(coarse["root_value_budget"].max()),
            "coarse_root_max_gradient_budget": float(coarse["root_gradient_budget"].max()),
            "minimum_monotonicity_margin": float(model.margin.min())})
        np.savez_compressed(args.output_dir/"POLICY_RESIDUAL.npz", policies=q, independent_values=scalar,
            values=evaluated["value"], gradients=evaluated["gradient"], finite_differences=fd,
            dual_gaps=evaluated["gap"], lp_values=lp_values, support_values=support_values,
            coarse_value_error=value_diff, coarse_gradient_error=grad_diff,
            coarse_value_budget=coarse["root_value_budget"], coarse_gradient_budget=coarse["root_gradient_budget"],
            integer_policies=counts)
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        (args.output_dir/"QUALIFICATION.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"all_passed": report["all_passed"], "elapsed_seconds": report["elapsed_seconds"]}), flush=True)


if __name__ == "__main__":
    main()
