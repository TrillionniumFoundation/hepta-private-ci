"""Predeclared inputs and finite work limits; not a population claim."""
from itertools import product

SCHEMA = "ndu.scalar-recourse-qualification.v1"
UPSTREAM_REF = "31d260c8bfb49391f11be8cf73d928e331c7e391"
DRIVER = dict(dt=.5, discount=.4, utility_curvature=.15, risk_weight=.3)
BISECTION_STEPS = 40
ROOT_TOLERANCE = 4e-14
FD_STEP = 2e-6
SEAM_STEP = 2**-22
SLSQP_ITERATIONS = 100
SLSQP_FTOL = 1e-13
SOFT_SECONDS = 480
DATA_WRITE_CAP = 30 * 1024 * 1024
FINAL_REPORT_CAP = 1024 * 1024
CASE_FILE_CAP = 65536
LIMITS = {
    "candidate_solves": 62, "candidate_reduced_calls": 16,
    "late_brent_attempts": 77, "brent_attempts": 14000,
    "brent_function_evaluations": 2000000, "oracle_values": 2700,
    "policy_batch_constructions": 65, "policy_batch_evaluations": 61000,
    "finite_difference_coordinates": 1240,
    "slsqp_attempts": 124, "slsqp_objective_calls": 47616,
    "slsqp_callbacks": 12400, "gamma_vertices": 38998,
    "dp_calls": 3, "checks": 6000, "cases": 80,
}
TOL = dict(value=3e-12, gradient=4e-8, gamma=3e-11,
           candidate_gap=3e-9, late_share=3e-11, slope=3e-10,
           seam=2e-4, slsqp_value=3e-8, slsqp_gap=8e-6,
           feasible=3e-10, grid=4e-11)


def profiles():
    rows = []
    domains = (
        ("published_train", (.5, 1.5), (.25, .45, .65, .75), (0., .1, .2)),
        ("published_development", (.375, .875, 1.25, 1.875),
         (.27, .52, .73), (.03, .13, .28)),
    )
    for label, budgets, probabilities, prices in domains:
        for budget, deadline, price in product(budgets, probabilities, prices):
            rows.append(dict(label=label, budget=budget,
                             deadline_probability=deadline, service_cost=price))
    rows.extend((dict(label="known_regression", budget=1.,
                      deadline_probability=.35, service_cost=.15),
                 dict(label="valid_high_price_edge", budget=2.,
                      deadline_probability=.35, service_cost=1.)))
    return rows


def interior_policy():
    return [[.04, .06, .02, .03], [.12, .07, .02, .09],
            [.03, .11, .13, .08], [.16, .04, .05, .07],
            [.05, .12, .06, .15]]


def optimizer_starts():
    return [interior_policy(),
            [[.11, .03, .07, .01], [.02, .13, .04, .08],
             [.09, .02, .11, .03], [.05, .12, .02, .06],
             [.08, .04, .10, .01]]]
