"""Fixed target systems and bounded numerical solves; exact outer scope separate."""
from fractions import Fraction
import numpy as np
import active_projection
from policy_cell import build_cell
from safe_q import exact_dual
from cell_io import array_hash
from cell_data import count


def form_system(worlds, parent, work, budget):
    matrices, inner, outer, identities, records = [], [], [], [], []
    for world in worlds:
        budget()
        cell = build_cell(world["graph"], world["H"].tolist(),
            world["original_scores"][:, [0, 4, 5]].tolist(), world["desired"],
            parent[:3].tolist(), work, budget)
        if cell["support"] != world["target_support"]:
            raise ArithmeticError("independent positive support differs")
        rows = np.asarray(cell["matrix"], dtype=np.float64).reshape(-1, 147)
        lower = np.asarray(cell["outer_rhs"], dtype=np.float64)
        upper = np.asarray(cell["inner_rhs"], dtype=np.float64)
        matrices.append(rows); outer.append(lower); inner.append(upper)
        identities.extend(dict(world_index=world["world_index"], **item)
            for item in cell["identities"])
        records.append(dict(world_index=world["world_index"], rows=len(rows),
            support_nodes=len(cell["support"]), support_unique=world["support_unique"],
            matrix_sha256=array_hash(rows), inner_rhs_sha256=array_hash(upper),
            outer_rhs_sha256=array_hash(lower)))
    matrix = np.concatenate(matrices) if matrices else np.empty((0, 147))
    bounds = dict(inner=np.concatenate(inner) if inner else np.empty(0),
                  outer=np.concatenate(outer) if outer else np.empty(0))
    count(work, budget, "matrix_entries_materialized", matrix.size)
    return matrix, bounds, identities, records


def scope(proof, support_rows, identities, worlds):
    if not proof["recorded_constraint_ball_excluded"]:
        return dict(kind="NO_EXCLUSION")
    involved = sorted({identities[int(i)]["world_index"] for i in support_rows})
    unique = {w["world_index"]: w["support_unique"] for w in worlds}
    necessary = bool(involved) and all(unique[index] for index in involved)
    return dict(kind=("ONE_GRAPH_UPPER_UNATTAINABLE" if necessary and len(involved) == 1
        else "JOINT_ALL_GRAPH_UPPER_UNATTAINABLE" if necessary else "FIXED_SUPPORT_CELLS_ONLY"),
        involved_world_indices=involved, every_involved_support_unique=necessary,
        conditional_on_numeric_and_source_premises=True,
        rules_out_other_optimal_ties=necessary)


def single_row_bound(matrix, outer, parent_q, work, budget):
    """First row with an exact strict Cauchy exclusion; no optimizer or head."""
    q2 = sum((Fraction(float(v)) ** 2 for v in np.asarray(parent_q).flat), Fraction(0))
    threshold = q2 / 8
    for index, rhs in enumerate(outer):
        count(work, budget, "single_row_outer_checks")
        if rhs <= 0:
            continue
        row = [Fraction(float(v)) for v in matrix[index]]
        norm2 = sum((v * v for v in row), Fraction(0))
        count(work, budget, "single_row_exact_norm_words", len(row))
        if norm2 <= 0:
            raise ArithmeticError("constant rows must be classified by the builder")
        b = Fraction(float(rhs))
        multiplier = b / norm2
        lower = multiplier * b - multiplier * multiplier * norm2 / 2
        count(work, budget, "single_row_exact_dual_checks")
        if lower > threshold:
            return dict(row_index=index, multiplier=multiplier, row_norm_squared=norm2,
                rhs=b, lower_bound=lower, original_ball_objective_bound=threshold,
                recorded_constraint_ball_excluded=True)
    return dict(recorded_constraint_ball_excluded=False,
        claim="No single-row certificate found; no joint feasibility conclusion")


def solve_one(kind, matrix, rhs, outer, parent_q, work, budget, seal=None):
    """At most one cold call per kind, no tolerance changes or partial-vector claims."""
    if kind not in ("inner", "outer"):
        raise ValueError("fixed solve kind")
    attempts = work.setdefault("solvers", {})
    if kind in attempts:
        raise RuntimeError("duplicate solver attempt prohibited")
    entry = attempts[kind] = dict(status="STARTED", work={}, exact_dual_work={})
    count(work, budget, "solver_adapter_invocations_attempted")
    if len(rhs) == 0:
        entry.update(status="EMPTY_SYSTEM", numerical_optimizer_calls=0)
        return np.zeros(147), np.zeros(0), dict(lower_bound=Fraction(0),
            original_ball_objective_bound=sum((Fraction(float(v)) ** 2
                for v in np.asarray(parent_q).flat), Fraction(0)) / 8,
            recorded_constraint_ball_excluded=False)
    entry["numerical_optimizer_calls"] = 1
    try:
        point, multipliers, report = active_projection.solve_dual(
            matrix, rhs, entry["work"], budget)
    except active_projection.SolverAbstained as error:
        entry.update(status="ABSTAINED", reason=str(error),
            infeasibility_proved=False, partial_primal_dual_vectors_available=False)
        return None
    entry.update(status="NUMERICAL_RETURNED", report=report)
    if seal is not None:
        entry["returned_vectors_artifact"] = seal(kind, point, multipliers)
    count(work, budget, "solver_returns_completed")
    # A multiplier from either QP is only evaluated against the necessary OUTER.
    proof = exact_dual(matrix, outer, multipliers, parent_q,
        entry["exact_dual_work"], budget)
    entry.update(status="EXACT_OUTER_BOUND_EVALUATED", outer_bound=proof)
    return point, multipliers, proof
