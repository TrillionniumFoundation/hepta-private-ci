"""One parent phase: one inner proposal and an optional outer proof-only solve."""
import numpy as np
from cell_solve import form_system, single_row_bound, solve_one, scope
from cell_validate import validate_candidate
from cell_io import array_hash, save, save_arrays


def run_parent(fit, base, worlds, original, directory, modules,
               work, budget, stage, method_sha256):
    value_graph, data_contract, exact = modules
    parent = data_contract.head(base)
    stage("FORM_FIXED_SYSTEM")
    matrix, bounds, identities, records = form_system(worlds, parent, work, budget)
    bound_pin = save_arrays(directory / "RECORDED_RHS.npz",
        inner=bounds["inner"], outer=bounds["outer"])
    save(directory / "SYSTEM.json", dict(fit=fit, rows=len(matrix), dimensions=147,
        matrix_sha256=array_hash(matrix), inner_rhs_sha256=array_hash(bounds["inner"]),
        outer_rhs_sha256=array_hash(bounds["outer"]), rhs_archive=bound_pin,
        identities=identities, worlds=records, method_sha256=method_sha256,
        parent_head_sha256=array_hash(parent), dense_matrix_saved=False))
    stage("EXACT_SINGLE_ROW_OUTER_SCAN")
    single = single_row_bound(matrix, bounds["outer"], parent[:3], work, budget)
    if single["recorded_constraint_ball_excluded"]:
        single["scope"] = scope(single, [single["row_index"]], identities, worlds)
        save(directory / "SINGLE_ROW_OUTER_CERTIFICATE.json", single)
        return dict(status="EXACT_OUTER_CELL_EXCLUDED", certificate=single,
            candidate_created=False, neural_gradients=0, production_promotions=0)
    save(directory / "SINGLE_ROW_SCAN.json", single)

    def seal(kind, point, multipliers):
        return save_arrays(directory / (kind.upper() + "_RETURNED_VECTORS.npz"),
            point=point, multipliers=multipliers)

    stage("INNER_NUMERICAL_SOLVE")
    inner = solve_one("inner", matrix, bounds["inner"], bounds["outer"],
        parent[:3], work, budget, seal)
    candidate = None
    if inner is not None:
        point, multipliers, proof = inner
        proof["scope"] = scope(proof, np.flatnonzero(multipliers), identities, worlds)
        save(directory / "INNER_MULTIPLIER_OUTER_BOUND.json", proof)
        if proof["recorded_constraint_ball_excluded"]:
            return dict(status="EXACT_OUTER_CELL_EXCLUDED", certificate=proof,
                candidate_created=False, neural_gradients=0, production_promotions=0)
        stage("ONE_REPRESENTED_INNER_CANDIDATE_VALIDATION")
        candidate = validate_candidate(base, point, worlds, original, directory,
            modules, work, budget, method_sha256)
        save(directory / "CANDIDATE_RESULT.json", candidate)
        if candidate["fixed_support_cell_qualified"]:
            return dict(status="FIXED_B_CELL_AND_UPPER_ATTAINED", candidate=candidate,
                candidate_created=True, neural_gradients=0, production_promotions=0)
    stage("OUTER_PROOF_ONLY_NUMERICAL_SOLVE")
    outer = solve_one("outer", matrix, bounds["outer"], bounds["outer"],
        parent[:3], work, budget, seal)
    if outer is None:
        return dict(status="UNKNOWN_OUTER_SOLVER_ABSTAINED", candidate=candidate,
            candidate_created=candidate is not None, neural_gradients=0, production_promotions=0)
    _, multipliers, proof = outer
    proof["scope"] = scope(proof, np.flatnonzero(multipliers), identities, worlds)
    save(directory / "OUTER_MULTIPLIER_CERTIFICATE.json", proof)
    # This point is a proof instrument, never a second model proposal.
    return dict(status="EXACT_OUTER_CELL_EXCLUDED" if proof["recorded_constraint_ball_excluded"]
        else "UNKNOWN_NO_OUTER_EXCLUSION", certificate=proof, candidate=candidate,
        candidate_created=candidate is not None, outer_point_used_as_candidate=False,
        neural_gradients=0, production_promotions=0)
