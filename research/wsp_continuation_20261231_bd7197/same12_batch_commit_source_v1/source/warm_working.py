"""Strict in-process warm seeds for the fixed 128 exact BP projections.
No external warm record is loaded. A warm seed carries no previous dual, target, or factorization.
The caller may separately use the independently checked identity-QP factor cache.
These objects carry source-bound provenance, not an authorization or security boundary.
"""
from collections import namedtuple
from .rational import Q, N, need

MAX_SEEDS = 127
ROW_COUNT = 379
VerifiedWorking = namedtuple("VerifiedWorking", (
    "step", "point", "working", "active_rows", "domain",
    "kkt_completed", "qp_returned", "arithmetic"))

def begin(a, emit):
    """Called once only by the explicitly enabled BP source path."""
    a.due()
    need(all(type(v) is int and v == 0 for k, v in a.counts.items()
             if k.startswith("warm_")), "FRESH_WARM_COUNTERS")
    a.mark("warm_BP_paths_started", cap=1)
    emit("WARM_BP_INTENT", {"mode": "PREVIOUS_VERIFIED_WORKING_ONLY",
         "first_projection_cold": True, "maximum_seed_consumptions": MAX_SEEDS,
         "all128_independent_KKT_required": True, "external_seed_inputs": 0})

def _indices(value, limit, code):
    need(type(value) is tuple and len(value) <= limit, code + "_SHAPE")
    need(all(type(i) is int and 0 <= i < ROW_COUNT for i in value),
         code + "_EXACT_INT_RANGE")
    need(tuple(sorted(value)) == value and len(set(value)) == len(value),
         code + "_SORTED_UNIQUE")
    return value

def _domain(rows, a):
    """Freeze numeric row identity by immutable values; origin is not a coefficient."""
    need(type(rows) is tuple and len(rows) == ROW_COUNT, "WARM_ALL379_ROWS")
    frozen = []
    for row in rows:
        a.due()
        need(type(row) is dict and set(row) == {"name", "constant", "coefficients", "origin"},
             "WARM_ROW_SCHEMA")
        need(type(row["name"]) is str and type(row["constant"]) is Q
             and type(row["coefficients"]) is tuple and len(row["coefficients"]) == N
             and all(type(v) is Q for v in row["coefficients"]), "WARM_NUMERIC_ROW")
        frozen.append((row["name"], row["constant"], row["coefficients"]))
    a.mark("warm_domain_snapshots_completed", cap=2*MAX_SEEDS)
    return tuple(frozen)

def capture(result, checked, rows, step, a, emit):
    """Only after the unchanged KKT call and projection save have returned."""
    a.mark("warm_seed_captures_attempted", cap=MAX_SEEDS)
    need(type(step) is int and 1 <= step <= MAX_SEEDS, "WARM_CAPTURE_STEP")
    need(a.counts.get("warm_BP_paths_started") == 1
         and a.counts.get("warm_seed_captures_attempted") == step
         and a.counts.get("warm_seed_captures_completed", 0) == step-1
         and a.counts.get("warm_seed_consumptions_completed", 0) == step-1
         and a.counts.get("BP_projected_updates_completed") == step
         and a.counts.get("BP_backwards_returned") == step, "WARM_CAPTURE_ORDER")
    need(type(result) is dict and type(checked) is dict, "WARM_RETURN_OBJECTS")
    need(result.get("status") == "QP_CANDIDATE_RETURNED"
         and type(result.get("iterations")) is int and 1 <= result["iterations"] <= 64,
         "WARM_QP_RETURN")
    need(checked.get("schema") == "hepta.same12.independent-dense-kkt.v5"
         and checked.get("label") == "BP_PROJECTION_"+str(step)
         and checked.get("SPD") == {"method": "EXACT_144_ENTRY_IDENTITY", "positive": True}
         and all(checked.get(k) is True for k in (
             "all379_primal_feasible", "all379_complementarity",
             "all12_stationarity", "unique_minimum_of_supplied_QP")),
         "WARM_COMPLETED_INDEPENDENT_KKT")
    point = a.state(result["point"])
    need(point == checked.get("point") and result["dual"] == checked.get("sparse_dual"),
         "WARM_SAME_RETURNED_POINT_AND_DUAL")
    working = _indices(result["working"], N, "WARM_WORKING")
    active = _indices(checked["active_rows"], ROW_COUNT, "WARM_ACTIVE")
    need(set(working).issubset(active), "WARM_PREVIOUSLY_VERIFIED_ACTIVE_ROWS")
    completed = a.counts.get("independent_KKT_completed")
    returned = a.counts.get("qp_calls_returned")
    need(type(completed) is int and completed >= step
         and type(returned) is int and returned >= completed, "WARM_CHECKER_RETURN_ORDINAL")
    seed = VerifiedWorking(step, point, working, active, _domain(rows, a),
                           completed, returned, a)
    emit("WARM_SEED_CAPTURE_RETURN", {"step": step, "working": working,
         "previous_verified_active_row_count": len(active),
         "independent_KKT_completed_ordinal": completed,
         "qp_calls_returned_ordinal": returned, "independent_check_replayed": False,
         "projection_save_returned_before_capture": True})
    a.mark("warm_seed_captures_completed")
    return seed

def _independent_rows(rows, working, a):
    """Deterministic exact rank check, at most 12 by 12, with existing bit limits."""
    a.mark("warm_rank_checks_attempted", cap=MAX_SEEDS)
    work = [list(rows[index]["coefficients"]) for index in working]
    pivot_row, pivots = 0, []
    for col in range(N):
        a.due()
        if pivot_row == len(work):
            break
        pivot = next((r for r in range(pivot_row, len(work)) if work[r][col] != 0), None)
        if pivot is None:
            continue
        if pivot != pivot_row:
            work[pivot_row], work[pivot] = work[pivot], work[pivot_row]
        for r in range(pivot_row + 1, len(work)):
            if work[r][col] == 0:
                continue
            a.mark("warm_rank_eliminations_attempted", cap=MAX_SEEDS*66)
            factor = a.div(work[r][col], work[pivot_row][col])
            work[r][col] = Q()
            for j in range(col + 1, N):
                a.mark("warm_rank_updates_attempted", cap=MAX_SEEDS*506)
                work[r][j] = a.sub(work[r][j], a.mul(factor, work[pivot_row][j]))
                a.mark("warm_rank_updates_completed")
            a.mark("warm_rank_eliminations_completed")
        pivots.append(col)
        pivot_row += 1
    need(pivot_row == len(working), "WARM_WORKING_ROWS_DEPENDENT")
    a.mark("warm_rank_checks_completed")
    return tuple(pivots)

def initial_working(seed, matrix, rows, start, a, emit, label):
    """Consume once, after the original full feasibility/shape checks."""
    a.mark("warm_seed_consumptions_attempted", cap=MAX_SEEDS)
    emit("WARM_SEED_CONSUME_INTENT", {"label": label,
         "attempt_ordinal": a.counts["warm_seed_consumptions_attempted"]})
    need(type(seed) is VerifiedWorking and seed.arithmetic is a, "WARM_IN_PROCESS_SEED")
    need(type(seed.step) is int and 1 <= seed.step <= MAX_SEEDS
         and label == "BP_PROJECTION_"+str(seed.step+1), "WARM_ADJACENT_STEP_LABEL")
    need(a.counts.get("warm_BP_paths_started") == 1
         and a.counts.get("warm_seed_captures_completed") == seed.step
         and a.counts.get("warm_seed_consumptions_attempted") == seed.step
         and a.counts.get("warm_seed_consumptions_completed", 0) == seed.step-1
         and a.counts.get("BP_projected_updates_completed") == seed.step
         and a.counts.get("BP_backwards_returned") == seed.step+1,
         "WARM_ONE_USE_SEQUENTIAL_PREFIX")
    need(a.counts.get("independent_KKT_completed") == seed.kkt_completed
         and a.counts.get("qp_calls_returned") == seed.qp_returned,
         "WARM_NO_INTERVENING_QP_OR_KKT")
    need(start == seed.point, "WARM_CURRENT_POINT_EQUALS_VERIFIED_POINT")
    need(_domain(rows, a) == seed.domain, "WARM_SAME_NUMERIC_DOMAIN")
    a.mark("warm_domain_rows_compared", ROW_COUNT, cap=MAX_SEEDS*ROW_COUNT)
    for i in range(N):
        for j in range(N):
            need(matrix[i][j] == Q(int(i == j)), "WARM_ONLY_EXACT_EUCLIDEAN_PROJECTION")
            a.mark("warm_identity_entries_compared", cap=MAX_SEEDS*N*N)
    working = _indices(seed.working, N, "WARM_WORKING")
    active = _indices(seed.active_rows, ROW_COUNT, "WARM_ACTIVE")
    need(set(working).issubset(active), "WARM_VERIFIED_ACTIVE_SUBSET")
    for index in working:
        need(a.row(rows[index], start, "warm_current_zero") == 0, "WARM_CURRENT_ZERO_SLACK")
    pivots = _independent_rows(rows, working, a)
    emit("WARM_WORKING_ACCEPTED", {"label": label, "source_step": seed.step,
         "working": working, "rank_pivot_columns": pivots,
         "current_zero_rows_checked": len(working),
         "same379_numeric_domain": True, "same_verified_start": True,
         "all379_independent_KKT_still_required_after_solver": True,
         "previous_seed_dual_target_or_factorization_reused": False,
         "reuse_statement_scope": "STRICT_WARM_SEED_ONLY_NOT_CALLER_FACTOR_CACHE"})
    a.mark("warm_seed_consumptions_completed")
    return working
