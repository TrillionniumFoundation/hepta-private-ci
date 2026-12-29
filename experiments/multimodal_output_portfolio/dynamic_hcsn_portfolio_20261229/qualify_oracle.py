"""Independent finite-event optimization and derivative checks of the oracle."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.special import logsumexp

from oracle import Profile, scalar_terms, solve, value


def gain(x, profile):
    # Independent algebra, deliberately defined outside the oracle's helpers.
    a = 51 * profile.budget / 160
    return (1 - np.exp(-a * np.asarray(x))) / (1 - np.exp(-a))


def risk(costs, probabilities, eta):
    if eta == 0:
        return float(np.dot(costs, probabilities))
    mask = probabilities > 0
    return float(logsumexp(eta * costs[mask], b=probabilities[mask]) / eta)


def reference_early(x, profile):
    initial = gain(x, profile)
    deadline = ((initial[None, :] - np.eye(4)) ** 2).sum(1)
    end = np.broadcast_to(x, (4, 4)).copy()
    for j in range(4):
        end[j, j] = 1 - np.sum(np.delete(x, j))
    continued = ((gain(end, profile) - np.eye(4)) ** 2).sum(1)
    probabilities = np.repeat([profile.hazard / 4, (1 - profile.hazard) / 4], 4)
    return risk(np.r_[deadline, continued], probabilities, profile.eta)


def first_difference(f, x, h):
    return (f(x - 2*h) - 8*f(x - h) + 8*f(x + h) - f(x + 2*h)) / (12*h)


def second_difference(f, x, h):
    return (-f(x + 2*h) + 16*f(x + h) - 30*f(x) + 16*f(x - h) - f(x - 2*h)) / (12*h*h)


def optimize_early():
    rng = np.random.default_rng(292903)
    records = []
    for budget in (.25, 1., 2.):
        for hazard, eta in ((.01, 0.), (.1, 2.), (.5, .5), (.9, 8.)):
            p = Profile(budget, hazard, eta)
            expected = solve(p)
            for repeat in range(2):
                initial = rng.dirichlet(np.ones(5))[:4]
                answer = minimize(reference_early, initial, args=(p,), method="SLSQP",
                    bounds=[(0., 1.)]*4,
                    constraints={"type": "ineq", "fun": lambda x: 1 - np.sum(x)},
                    options={"ftol": 2e-13, "maxiter": 500})
                feasible = bool(np.min(answer.x) >= -1e-9 and np.sum(answer.x) <= 1 + 1e-9)
                gap = float(answer.fun - expected["optimum"])
                share_error = float(np.max(np.abs(answer.x - expected["early_allocation"][:4])))
                records.append(dict(budget=budget, hazard=hazard, eta=eta, repeat=repeat,
                    optimizer_success=bool(answer.success), message=str(answer.message),
                    iterations=int(answer.nit), shares=answer.x.tolist(), feasible=feasible,
                    reference_value=float(answer.fun), oracle_value=expected["optimum"],
                    value_difference=gap, share_max_abs_error=share_error,
                    passed=bool(answer.success and feasible and abs(gap) <= 2e-9 and share_error <= 2e-5)))
    return records


def optimize_late():
    rng = np.random.default_rng(292904)
    records = []
    for case in range(12):
        p = Profile((.25, 1., 2.)[case % 3], .25, 2.)
        early = rng.dirichlet(np.ones(5))[:4]
        target, remaining = case % 4, 1 - np.sum(early)
        goal = np.eye(4)[target]
        objective = lambda late: float(np.sum((gain(early + late, p) - goal)**2))
        answer = minimize(objective, rng.dirichlet(np.ones(4))*remaining, method="SLSQP",
            bounds=[(0., remaining)]*4,
            constraints={"type": "ineq", "fun": lambda y: remaining - np.sum(y)},
            options={"ftol": 2e-13, "maxiter": 500})
        expected = goal * remaining
        error = float(np.max(np.abs(answer.x - expected)))
        gap = float(answer.fun - objective(expected))
        feasible = bool(np.min(answer.x) >= -1e-9 and np.sum(answer.x) <= remaining + 1e-9)
        records.append(dict(case=case, budget=p.budget, early=early.tolist(), target=target,
            remaining=float(remaining), late=answer.x.tolist(), optimizer_success=bool(answer.success),
            message=str(answer.message), action_max_abs_error=error, value_difference=gap,
            feasible=feasible, passed=bool(answer.success and feasible and error <= 1e-6 and abs(gap) <= 2e-9)))
    return records


def optimize_blind():
    records = []
    for hazard, eta in ((.1, 0.), (.1, 2.), (.5, 0.), (.5, 8.)):
        p = Profile(1., hazard, eta)
        probabilities = np.repeat([hazard/4, (1-hazard)/4], 4)
        def objective(actions):
            early, late = actions[:4], actions[4:]
            costs = np.r_[np.sum((gain(early, p)[None, :] - np.eye(4))**2, axis=1),
                np.sum((gain(early + late, p)[None, :] - np.eye(4))**2, axis=1)]
            return risk(costs, probabilities, eta)
        answer = minimize(objective, np.full(8, .1), method="SLSQP", bounds=[(0., 1.)]*8,
            constraints={"type": "ineq", "fun": lambda y: 1 - np.sum(y)},
            options={"ftol": 2e-13, "maxiter": 500})
        error = abs(float(answer.fun)-.75)
        feasible = bool(np.min(answer.x) >= -1e-9 and np.sum(answer.x) <= 1 + 1e-9)
        records.append(dict(hazard=hazard, eta=eta, actions=answer.x.tolist(),
            optimizer_success=bool(answer.success), message=str(answer.message),
            feasible=feasible, value=float(answer.fun), value_error=error,
            passed=bool(answer.success and feasible and error <= 2e-9)))
    return records


def derivative_checks():
    records = []
    for budget in (.25, 1., 2.):
        for hazard, eta in ((.1, .5), (.25, 2.), (.9, 8.)):
            p = Profile(budget, hazard, eta)
            result = solve(p)
            u = result["early_allocation"][0]
            u_probe = .43 * result["blind_early_per_modality"]
            scalar = scalar_terms(u_probe, p)
            independent = lambda x: reference_early(np.full(4, x), p)
            h = 2e-4
            first = first_difference(independent, u_probe, h)
            second = second_difference(independent, u_probe, h)
            by_eta = lambda eta: solve(Profile(budget, hazard, eta))["early_allocation"][0]
            by_hazard = lambda hazard: solve(Profile(budget, hazard, eta))["early_allocation"][0]
            eta_fd = first_difference(by_eta, eta, 2e-4)
            hazard_fd = first_difference(by_hazard, hazard, 2e-5)
            errors = dict(first=abs(first-scalar["first"]), second=abs(second-scalar["second"]),
                eta=abs(eta_fd-result["du_deta"]), hazard=abs(hazard_fd-result["du_dhazard"]))
            records.append(dict(budget=budget, hazard=hazard, eta=eta, optimum_u=u,
                probe_u=u_probe, analytic_first=scalar["first"], numerical_first=first,
                analytic_second=scalar["second"], numerical_second=second,
                analytic_du_eta=result["du_deta"], numerical_du_eta=eta_fd,
                analytic_du_hazard=result["du_dhazard"], numerical_du_hazard=hazard_fd,
                absolute_errors=errors,
                passed=bool(errors["first"] < 2e-8 and errors["second"] < 2e-6
                    and errors["eta"] < 2e-8 and errors["hazard"] < 2e-8)))
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    options = parser.parse_args()
    output = Path(options.output)
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    grid = [solve(Profile(budget, hazard, eta)) for budget in (.25, 1., 2.)
        for hazard in (.01, .1, .25, .5, .9, .99) for eta in (0., .5, 2., 8.)]
    for item in grid:
        item["passed"] = (item["gain_over_wait"] > 0 and item["gain_over_blind"] > 0
            and item["du_deta"] > 0 and item["du_dhazard"] > 0
            and abs(item["first_order_residual"]) < 2e-12 and item["scalar_curvature"] > 0)
    groups = dict(grid=grid, independent_full_early=optimize_early(),
        independent_late=optimize_late(), independent_blind=optimize_blind(),
        independent_derivatives=derivative_checks())
    boundaries = []
    for hazard in (0., 1.):
        item = solve(Profile(1., hazard, 2.))
        expected = 0. if hazard == 0 else item["blind_early_per_modality"]
        boundaries.append(dict(hazard=hazard, actual=item["early_allocation"][0], expected=expected,
            passed=abs(item["early_allocation"][0]-expected) < 1e-14))
    groups["boundary_profiles"] = boundaries
    result = dict(schema="hepta.dynamic-hcsn-oracle-qualification.v1",
        environment=dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__),
        source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(Path(__file__).parent.glob("*.py"))},
        results=groups, elapsed_seconds=time.perf_counter()-started,
        passed=all(record["passed"] for records in groups.values() for record in records),
        limitations=["Finite declared event model; not natural multimodal quality.",
            "SLSQP uses different objective code but is not an interval proof.",
            "The theoretical global result requires the assumptions in THEORY_ZH.md."])
    (output / "ORACLE_QUALIFICATION.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({key: value for key, value in result.items() if key != "results"}, allow_nan=False))
    if not result["passed"]:
        raise AssertionError("one or more independent oracle checks failed; retain this run")


if __name__ == "__main__":
    main()
