"""Full-matrix and independently expanded physical-flow witness checks."""
from fractions import Fraction as F
from a16_model_types import ACTIONS, ProposalFiniteModel, need
from a16_solver import coefficient_intervals
from a16_occupation_lp import (ProposalOccupationLP, occupation_lp, verify_primal,
                              verify_dual_lower, verify_farkas)
from exact_simplex import Problem
from lp_policy import ContinuousPublicPolicy
from lp_flow import expand_paths, check_constraints

def bind_model_lp(model, lp, modules):
    need(type(model) is ProposalFiniteModel and type(lp) is ProposalOccupationLP
         and model.identity == lp.model_identity, "Exact source model to typed LP seal")
    coefficients = coefficient_intervals(model, modules)
    need(lp.coefficient_intervals == coefficients
         and occupation_lp(model, lp.constraints, coefficients) == lp,
         "Rebuild every coefficient, variable, row, bound and complete matrix from model")
    return True

def dense_problem(lp, endpoint):
    need(type(lp) is ProposalOccupationLP and endpoint in ("lower", "upper"),
         "Exact typed LP and declared endpoint")
    width = len(lp.variables)
    matrix = tuple(tuple(dict(row).get(j, F(0)) for j in range(width))
                   for row in lp.matrix)
    objective = lp.objective_lower if endpoint == "lower" else lp.objective_upper
    return Problem(matrix, lp.rhs, objective)

def flow_primal(model, lp, flow):
    need(flow["model_identity"] == model.identity == lp.model_identity,
         "Same exact full model in all flow and matrix records")
    occupation = dict(flow["action_occupancy"])
    values = [occupation[sid][ai] for sid in sorted(occupation) for ai in range(5)]
    need(len(values) == 5 * len(model.nodes), "All state-action occupation variables")
    values += [F(0)] * (len(lp.variables) - len(values))
    for name, row, target in zip(lp.row_names, lp.matrix, lp.rhs):
        found = [(i, c) for i, c in row if lp.variables[i] == "slack:" + name]
        if found:
            need(len(found) == 1, "One exact signed slack per non-flow row")
            i, coefficient = found[0]
            values[i] = (target - sum((c * values[j] for j, c in row), F(0))) / coefficient
    result = tuple(values)
    verify_primal(lp, result)
    check_constraints(flow, lp.constraints)
    return result

def reconstruct_policy(model, lp, primal, modules, max_paths=65536):
    bind_model_lp(model, lp, modules)
    verify_primal(lp, primal)
    rows = []
    for i, sid in enumerate(sorted(n.state_id for n in model.nodes)):
        mass = primal[5*i:5*i+5]
        visit = sum(mass, F(0))
        need(visit > 0, "Positive reachability before taking conditional ratios")
        rows.append((sid, tuple(x / visit for x in mass)))
    policy = ContinuousPublicPolicy(model.identity, tuple(rows))
    flow = expand_paths(model, policy, max_paths)
    need(flow_primal(model, lp, flow) == primal,
         "Complete-path reconstruction equals all original occupation and slack words")
    counts = policy.count16()
    return {"policy": policy, "actor": policy.actor_view(model), "flow": flow,
            "count16_rows": counts, "all_rows_on_count16_grid": counts is not None,
            "rounding_performed": False, "shared_neural_realizability_claimed": False}

def check_original_witness(lp, endpoint, lifted):
    need(endpoint in ("lower", "upper") and type(lifted) is dict, "Explicit endpoint witness")
    if not lifted["original_proof_available"]:
        need(lifted["reduced_check"].get("proof_available") is False, "No resource-limit proof")
        return {"proof_available": False}
    result = lifted["original_result"]
    if result["status"] == "infeasible":
        return verify_farkas(lp, result["farkas"])
    need(result["status"] == "optimal", "Finite acyclic flow cannot be unbounded")
    primal = verify_primal(lp, result["primal"])
    if endpoint == "lower":
        dual = verify_dual_lower(lp, result["dual"])
        need(dual["shifted_moment_lower"] == result["objective"] == primal["objective_lower"],
             "Lower primal-dual objective identity")
    else:
        # Generic verify_standard already checks upper B^T y <= c_upper on the full matrix.
        need(result["objective"] == primal["objective_upper"], "Upper primal objective identity")
        dual = None
    return {"primal": primal, "lower_dual": dual, "original_full_matrix_checked": True}
