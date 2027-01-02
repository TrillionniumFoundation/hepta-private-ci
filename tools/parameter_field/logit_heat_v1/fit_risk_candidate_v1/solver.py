"""One bounded analytic-Jacobian SLSQP call; no retries or hidden tuning."""
import time
import numpy as np
from scipy.optimize import minimize
from .audit import postcheck
from .geometry import Geometry
from .risk import ReducedRisk, MarginSystem, upper_cvar

MARGIN = 1.000001
RISK_LIMIT = -0.000001


class LimitReached(RuntimeError):
    pass


class Budget:
    def __init__(self, max_evaluations=5000, seconds=180.0):
        if (not isinstance(max_evaluations, int) or not 1 <= max_evaluations <= 5000 or
                not np.isfinite(seconds) or not 0 < seconds <= 180):
            raise ValueError("budget cannot exceed frozen 5000 evaluations / 180 seconds")
        self.max_evaluations, self.seconds = max_evaluations, float(seconds)
        self.started = time.perf_counter()
        self.evaluations, self.cache_hits = 0, 0
        self.callbacks = {}

    def check(self):
        if time.perf_counter() - self.started > self.seconds:
            raise LimitReached("cooperative wall budget exhausted")

    def charge(self, category, reserve_final=False):
        self.check()
        ceiling = self.max_evaluations - int(reserve_final)
        if self.evaluations >= ceiling:
            raise LimitReached("joint risk evaluation budget exhausted")
        self.evaluations += 1
        self.callbacks[category] = self.callbacks.get(category, 0) + 1

    def callback(self, category):
        self.check()
        self.callbacks[category] = self.callbacks.get(category, 0) + 1

    def report(self):
        return {"risk_evaluations": self.evaluations,
                "max_risk_evaluations": self.max_evaluations,
                "cache_hits": self.cache_hits, "callbacks": dict(self.callbacks),
                "wall_seconds": time.perf_counter() - self.started,
                "soft_wall_seconds": self.seconds, "scope": "one cumulative request ledger"}


class JointEvaluator:
    def __init__(self, risk, budget):
        self.risk, self.budget = risk, budget
        self.key, self.value = None, None

    def __call__(self, u):
        self.budget.check()
        key = np.ascontiguousarray(u).tobytes()
        if key == self.key:
            self.budget.cache_hits += 1
            return self.value
        self.budget.charge("joint_risk", reserve_final=True)
        value = self.risk.evaluate(u)
        self.key, self.value = key, value
        return value


def make_problem(arrays, vocabulary):
    geometry = Geometry(arrays["protected_hidden"], arrays["edit_hidden"],
                        float(arrays["variance"][0]), arrays["anchor_gram"])
    features = geometry.features(arrays["fit_hidden"])
    risk = ReducedRisk(features, arrays["active_columns"], vocabulary,
                       arrays["fit_parent_active_logits"],
                       arrays["fit_parent_logsumexp_outside"],
                       arrays["fit_parent_logsumexp_all"], arrays["fit_labels"],
                       arrays["fit_parent_label_logits"], arrays["fit_article_index"])
    margins = MarginSystem(
        geometry.L, arrays["active_columns"], vocabulary,
        arrays["edit_parent_active_logits"], arrays["edit_target_ids"],
        arrays["edit_parent_target_logits"], arrays["edit_outside_rival_max"],
        arrays["edit_outside_rival_id"])
    return geometry, risk, margins


def solve_once(arrays, vocabulary, budget):
    """The caller creates Budget before admission; no budget reset in this call."""
    budget.check()
    geometry, risk, margins = make_problem(arrays, vocabulary)
    budget.check()
    u0 = geometry.whiten(arrays["initial_D"])
    if u0.shape != (risk.ne, risk.ns):
        raise ValueError("original initialization shape")
    nu, na, k = risk.ne * risk.ns, risk.na, risk.tail_count
    result = {"schema": "hepta.fit-risk-solver.v1", "solver_calls": 0,
              "status": "running", "geometry": geometry.diagnostics,
              "normalizer_consistency_max_abs": risk.normalizer_error}
    conflicts = margins.immutable_conflicts(MARGIN)
    if conflicts:
        result.update(status="immutable_margin_conflict", numerical_candidate_accepted=False,
                      constraint_indices=conflicts,
                      scope="linear frozen-family condition, not an optimizer failure")
        result["budget"] = budget.report()
        return result, u0, geometry.coefficients(u0), geometry.unwhiten(u0)
    evaluator = JointEvaluator(risk, budget)
    last = {"x": None}
    try:
        initial = evaluator(u0)["article_nll_change"]
        tau0 = float(np.sort(initial)[-k])
        x0 = np.concatenate([u0.ravel(), [tau0], np.maximum(initial - tau0, 0)])
        last["x"] = x0.copy()
        result["initial"] = {"norm_objective": float(np.sum(u0 * u0) / 2),
                             "quarter_cvar": upper_cvar(initial, k),
                             "minimum_margin": float(np.min(margins.values(u0))),
                             "tau": tau0}
        def unpack(x):
            budget.check()
            if not np.isfinite(x).all():
                raise ValueError("nonfinite optimizer iterate")
            last["x"] = np.array(x, copy=True)
            return x[:nu].reshape(risk.ne, risk.ns), x[nu], x[nu + 1:]
        def objective(x):
            budget.callback("objective")
            u, _, _ = unpack(x)
            return float(np.sum(u * u) / 2)
        def objective_jac(x):
            budget.callback("objective_jac")
            unpack(x)
            return np.concatenate([x[:nu], np.zeros(1 + na)])
        def constraints(x):
            budget.callback("constraints")
            u, tau, z = unpack(x)
            article = evaluator(u)["article_nll_change"]
            return np.concatenate([margins.values(u) - MARGIN,
                                   z - article + tau,
                                   [RISK_LIMIT - tau - np.sum(z) / k]])
        def constraints_jac(x):
            budget.callback("constraints_jac")
            u, _, _ = unpack(x)
            rows = len(margins.offset)
            jac = np.zeros((rows + na + 1, nu + 1 + na))
            jac[:rows, :nu] = margins.matrix
            jac[rows:rows + na, :nu] = -evaluator(u)["article_jacobian"]
            jac[rows:rows + na, nu] = 1
            jac[rows:rows + na, nu + 1:] = np.eye(na)
            jac[-1, nu], jac[-1, nu + 1:] = -1, -1 / k
            return jac
        result["solver_calls"] = 1
        answer = minimize(
            objective, x0, jac=objective_jac, method="SLSQP",
            bounds=[(None, None)] * (nu + 1) + [(0, None)] * na,
            constraints=[{"type": "ineq", "fun": constraints,
                          "jac": constraints_jac}],
            options={"maxiter": 300, "ftol": 1e-10, "disp": False})
        last["x"] = answer.x.copy()
        result["optimizer"] = {
            "success": bool(answer.success), "status": int(answer.status),
            "message": str(answer.message), "iterations": int(answer.nit),
            "objective_evaluations": int(answer.nfev),
            "gradient_evaluations": int(answer.njev)}
        result["status"] = "optimizer_returned"
    except LimitReached as exc:
        result.update(status="budget_exhausted", failure=str(exc))
    except Exception as exc:
        result.update(status="failed_preserved",
                      failure={"type": type(exc).__name__, "message": str(exc)})
    chosen = u0 if last["x"] is None else last["x"][:nu].reshape(risk.ne, risk.ns)
    result["objective"] = float(np.sum(chosen * chosen) / 2)
    result["anchor_arithmetic"] = geometry.residual_report(chosen)
    try:
        budget.charge("independent_final_check")
        report = postcheck(geometry, chosen, arrays, vocabulary)
        result["postcheck"] = report
        accepted = (result.get("optimizer", {}).get("success", False) and
                    report["minimum_target_margin"] >= 1.0 and
                    report["quarter_cvar"] <= 0.0)
        result["numerical_candidate_accepted"] = bool(accepted)
        if result["status"] == "optimizer_returned":
            result["status"] = ("numerical_candidate_accepted" if accepted
                                else "numerical_candidate_rejected")
    except (LimitReached, ValueError, FloatingPointError) as exc:
        result["numerical_candidate_accepted"] = False
        result["postcheck_failure"] = str(exc)
    result["budget"] = budget.report()
    return result, chosen, geometry.coefficients(chosen), geometry.unwhiten(chosen)
