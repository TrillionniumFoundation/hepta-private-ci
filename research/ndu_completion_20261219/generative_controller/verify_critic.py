"""Independent numerical and information-boundary checks; synthetic labels only."""
import json
import math
from fractions import Fraction as F
from pathlib import Path

import mpmath as mp
import numpy as np
from scipy.optimize import minimize

import critic
import critic_inference
from critic_data import labeled_examples
from fit_critic import fit_suite
from freeze_decisions import HERE, sha, write


def verify():
    checks = []
    def check(name, condition):
        assert condition, name
        checks.append(name)
    feature = critic.features("a_c_", {"raw_text": "a_c_", "output_token_count": 16})
    check("seven feature contract", np.array_equal(feature, [1, 4/63, 0, 0, 1, 1, .25]))
    unicode_feature = critic.features("a_c_", {"raw_text": "aéc_", "output_token_count": 16})
    check("Unicode and unresolved features remain distinct", np.array_equal(unicode_feature, [1, 4/63, 0, 0, .5, 0, .25]))
    check("portable cancellation-aware reduction", critic_inference.dot([1.]*7, [1e16, 1., -1e16, 0., 0., 0., 0.]) == 1.)
    dot_rng = np.random.default_rng(2026121917)
    for case in range(32):
        a, b = dot_rng.uniform(-1, 1, 7), dot_rng.uniform(-10, 10, 7)
        exact_products_sum = sum((F.from_float(float(x)*float(y)) for x, y in zip(a, b)), F(0))
        check("exact rounded-product sum "+str(case), critic_inference.dot(a, b) == float(exact_products_sum))
    scalar = []
    mp.mp.dps = 80
    for target in (.4, .6, 1., 1.7, 2.7):
        for regularization in (.01, .1, 1.):
            fit = critic.fit_log_moment(np.ones((5, 1)), np.full(5, target), regularization)
            z, lam = mp.mpf(str(target)), mp.mpf(str(regularization))
            root = mp.findroot(lambda w: mp.exp(w)-z+lam*w, (mp.mpf(-2), mp.mpf(2)))
            error = abs(fit["weights"][0]-float(root))
            check("80-digit scalar root "+str((target, regularization)), error < 1e-8)
            scalar.append({"target": target, "lambda": regularization, "weight_error": error,
                           "float_gradient_norm": fit["gradient_norm"], "reference_weight_80_digit": str(root)})
    rng = np.random.default_rng(2026121907)
    multivariate = []
    for world in range(8):
        x = np.column_stack((np.ones(24), rng.uniform(-1, 1, (24, 6))))
        target = rng.uniform(math.exp(-1), math.e, 24)
        regularization = (.01, .1, 1.)[world % 3]
        fit = critic.fit_log_moment(x, target, regularization)
        def objective(w):
            total = 0.0
            for row, z in zip(x, target):
                dot = sum(a*b for a, b in zip(row, w))
                total += math.exp(dot)-z*dot
            return total/len(target)+regularization*sum(a*a for a in w)/2
        def gradient(w):
            predictions = [math.exp(sum(a*b for a, b in zip(row, w))) for row in x]
            return np.array([sum(row[j]*(p-z) for row, p, z in zip(x, predictions, target))/len(target)+regularization*w[j]
                             for j in range(x.shape[1])])
        reference = minimize(objective, np.zeros(7), jac=gradient, method="BFGS",
                             options={"gtol": 1e-10, "maxiter": 1000})
        w = np.asarray(fit["weights"])
        reference_gradient = float(np.linalg.norm(gradient(reference.x)))
        delta = float(np.linalg.norm(w-reference.x))
        gap = abs(objective(w)-reference.fun)
        check("independent BFGS objective "+str(world), gap < 1e-10)
        check("independent residual comparison "+str(world), delta <= (fit["gradient_norm"]+reference_gradient)/regularization+1e-9)
        point = rng.normal(0, .1, 7)
        value, grad, hess = critic.moment_value_gradient_hessian(x, target, point, regularization)
        finite = np.array([(objective(point+np.eye(7)[j]*1e-5)-objective(point-np.eye(7)[j]*1e-5))/2e-5 for j in range(7)])
        check("independent central derivative "+str(world), np.max(np.abs(finite-grad)) < 1e-8)
        check("lambda strong Hessian "+str(world), float(np.linalg.eigvalsh(hess)[0]) >= regularization-1e-12)
        multivariate.append({"world": world, "objective_difference": gap, "coefficient_distance": delta,
                             "reference_optimizer_success": bool(reference.success), "reference_gradient_norm": reference_gradient})
    # Exact two-dimensional ridge normal equations, independently evaluated with Fractions.
    rational_x = [(F(1), F(a)) for a in (0, 1, -1, 2)]
    rational_y = [F(0), F(1, 2), F(1), F(3, 4)]
    lam = F(1, 10)
    a = sum(row[0]**2 for row in rational_x)/4+lam
    b = sum(row[0]*row[1] for row in rational_x)/4
    d = sum(row[1]**2 for row in rational_x)/4+lam
    u = sum(row[0]*y for row, y in zip(rational_x, rational_y))/4
    v = sum(row[1]*y for row, y in zip(rational_x, rational_y))/4
    exact = ((d*u-b*v)/(a*d-b*b), (a*v-b*u)/(a*d-b*b))
    ridge = critic.fit_expected_value(rational_x, rational_y, float(lam))
    check("exact rational ridge oracle", max(abs(w-float(e)) for w, e in zip(ridge["weights"], exact)) < 1e-14)
    # Same expected features, but a dispersed continuation with a higher mean has lower entropic CE.
    x = np.tile(feature, (20, 1))
    q0 = np.full(20, .5)
    q1 = np.array([0.]*9+[1.]*11)
    ndu = {"stop": critic.fit_log_moment(x, np.exp(-q0), .01), "refine": critic.fit_log_moment(x, np.exp(-q1), .01)}
    expected = {"stop": critic.fit_expected_value(x, q0, .01), "refine": critic.fit_expected_value(x, q1, .01)}
    ndu_decision = critic.decide(feature, 16, ndu, "ndu", 0)
    expected_decision = critic.decide(feature, 16, expected, "expected_value", 0)
    true_refine_ce = -math.log(.45+.55*math.exp(-1))
    check("NDU distinguishes tail risk from higher conditional mean", ndu_decision["action"] == "initial"
          and expected_decision["action"] == "refine" and true_refine_ce < .5 < .55)
    heads = {"stop": {"weights": [-.5]+[0.]*6}, "refine": {"weights": [-.5]+[0.]*6}}
    check("exact tie stops", critic.decide(feature, 16, heads, "ndu", 0)["action"] == "initial")
    heads["refine"]["weights"][0] -= 1e-13
    check("no added numerical deadband", critic.decide(feature, 16, heads, "ndu", 0)["action"] == "refine")
    check("reserve rejects insufficient budget", critic.decide(feature, 16, heads, "ndu", 0, budget=79)["action"] == "initial")
    check("reserve permits exact budget boundary", critic.decide(feature, 16, heads, "ndu", 0, budget=80)["action"] == "refine")
    try:
        labeled_examples({}, {}, {}, "sealed_test")
    except ValueError:
        check("sealed labels rejected before lookup", True)
    else:
        raise AssertionError("sealed fitting accepted")
    def examples(split, offset, people):
        return [{"packet_index": offset+i, "experimental_split": split, "participant_id": people+str(i % 4),
                 "features": list(feature), "initial_output_tokens": 16, "refine_output_tokens": 8,
                 "quality": {variant: {"stop": "1/2", "refine": "0" if i < 9 else "1"}
                             for variant in ("cleaned", "known_projected")}} for i in range(20)]
    plan = json.loads((HERE/"CRITIC_PLAN.json").read_text())
    check("frozen plan identity", sha((HERE/"CRITIC_PLAN.json").read_bytes()) == critic.CRITIC_PLAN_SHA256)
    suite = fit_suite(examples("train", 0, "train"), examples("calibration", 32, "calibration"), plan)
    check("all 36 candidates retained", len(suite["candidates"]) == 36 and len(suite["selected"]) == 12)
    for key, candidate in suite["candidates"].items():
        eta = float(F(candidate["eta"]))
        rewards = []
        for i, decision in enumerate(candidate["calibration_decisions"]):
            refined = decision["action"] == "refine"
            q = (0. if i < 9 else 1.) if refined else .5
            rewards.append(q-eta*(16+8*refined))
        independently_computed = -math.log(sum(math.exp(-r) for r in rewards)/len(rewards))
        check("calibration includes initial cost "+key, abs(independently_computed-float(candidate["calibration_net_ce"])) < 1e-14)
    for family, selected in suite["selected"].items():
        tied = selected["within_tolerance_candidates"]
        check("calibration tie favors larger ridge "+family,
              F(selected["regularization"]) == max(F(suite["candidates"][k]["regularization"]) for k in tied))
    return {"schema": "hepta.ndu.conditional-critic-independent-verification.v1", "passed": True,
            "positive_checks": len(checks), "checks": checks, "scalar_80_digit_cases": scalar,
            "independent_bfgs_cases": multivariate, "ridge_exact_weights": [str(v) for v in exact],
            "tail_risk_example": {"stop_quality": .5, "refine_mean_quality": .55, "refine_true_entropic_ce": true_refine_ce,
                                  "ndu_action": ndu_decision["action"], "expected_value_action": expected_decision["action"]},
            "synthetic_only": True, "real_model_calls": 0, "sealed_targets_read": False,
            "float_diagnostics_are_strict_real_bounds": False,
            "source_sha256": {name: sha((HERE/name).read_bytes()) for name in
                              ("critic.py", "critic_inference.py", "critic_data.py", "fit_critic.py", "predict_critic.py", "verify_critic.py")}}


if __name__ == "__main__":
    result = verify()
    write(HERE/"critic_verification_results.json", result)
    print(json.dumps({"passed": result["passed"], "positive_checks": result["positive_checks"],
                      "scalar_cases": len(result["scalar_80_digit_cases"]), "bfgs_cases": len(result["independent_bfgs_cases"]),
                      "tail_risk_example": result["tail_risk_example"]}))
