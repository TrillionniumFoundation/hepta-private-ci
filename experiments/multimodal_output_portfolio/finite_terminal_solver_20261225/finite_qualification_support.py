"""Fixed synthetic fixtures and declared directional comparison tolerances."""
import hashlib
import numpy as np
from solver_problem import TerminalProblem, WorkPlan

STEPS = (2e-5, 1e-5)
TOLERANCE = 2e-7


def source_id(label):
    return hashlib.sha256(label.encode()).hexdigest()


def softmax(value):
    value = np.asarray(value, dtype=np.float64)
    exp = np.exp(value-value.max(axis=-1, keepdims=True))
    return exp/exp.sum(axis=-1, keepdims=True)


def direction(rng, shape):
    d = rng.normal(size=shape)
    return d/np.linalg.norm(d)


def fixture():
    rng = np.random.default_rng(202612281)
    beta = np.array([[.55, .30, .15], [.20, .35, .45]])
    support = .12+.76*rng.random((2, 3, 4))
    a = .25+.05*rng.random((2, 3, 3))
    a += np.array([[.28, .10, 0], [0, .12, .31]])[:, :, None]
    problem = TerminalProblem(beta, support, a, np.array([1/128, 1/128, .04, .04]),
                              ("candidate_0", "candidate_1", "candidate_2"),
                              source_id("synthetic-observation"), source_id("declared-joint-law"))
    initial = .2+.6*rng.random((2, 3, 4))
    plan = WorkPlan(6, 100000, (1, 2, 3), external_units=5)
    return problem, initial, plan


def replace(problem, group, d, amount):
    probabilities, support, coefficients = problem.probabilities, problem.support, problem.coefficients
    if group == "law_logits":
        probabilities = softmax(np.log(probabilities)+amount*d)
    elif group == "support":
        support = support+amount*d
    elif group == "coefficients":
        coefficients = coefficients+amount*d
    else:
        raise ValueError("Unknown problem parameter group")
    return TerminalProblem(probabilities, support, coefficients, problem.weights,
                           problem.candidate_ids, problem.input_digest, problem.law_source_id)


def check(rows, name, analytic, function):
    for h in STEPS:
        numeric = float((function(h)-function(-h))/(2*h))
        scaled = abs(numeric-analytic)/max(1., abs(numeric), abs(analytic))
        row = {"name": name, "step": h, "analytic": float(analytic),
               "central": numeric, "scaled_error": scaled, "tolerance": TOLERANCE}
        rows.append(row)
        if not np.isfinite(scaled) or scaled > TOLERANCE:
            raise AssertionError(row)
