"""Bounded exact constraint generation; every completed scan covers all 2048 rows."""
import time
from vertex_lp_work import ZERO, ONE, Work, Incomplete, ROUND_CAP, ACTIVE_CAP, need, record
from vertex_lp_fields import D, N, HARD, TOTAL, admit, row
from vertex_lp_dictionary import solve


def subproblem(matrix, active, mode, limit, work):
    size = 2*D + (mode == "strict_root_feasibility")
    coefficients, rhs = [], []
    for index in active:
        normal = row(matrix, index)
        signed = normal if index < HARD else tuple(work.neg(a) for a in normal)
        coefficients.append({j:a for j,a in enumerate(signed)}
                            | {D+j:work.neg(a) for j,a in enumerate(signed)})
        if mode == "strict_root_feasibility" and index >= HARD:
            coefficients[-1][2*D] = ONE
        rhs.append(ZERO)
    for j in range(2*D):
        coefficients.append({j:ONE})
        rhs.append(ONE)
    if mode == "strict_root_feasibility":
        coefficients.append({2*D:ONE})
        rhs.append(limit)
        objective = [ZERO]*(2*D) + [ONE]
    else:
        objective = list(matrix["g"]) + [work.neg(a) for a in matrix["g"]]
    need(len(objective) == size, "same_box_variables")
    return coefficients, rhs, objective


def scan(matrix, point, kappa, mode, work, progress):
    bad, cuts, groups = [], [], [0]*4
    progress["checked_rows"] = 0
    min_root = None
    for index in range(TOTAL):
        work.checkpoint()
        value = work.dot(row(matrix, index), point)
        violated = value > 0 if index < HARD else value < kappa
        if index >= HARD:
            min_root = value if min_root is None else min(min_root, value)
        if violated:
            bad.append(index)
            group = index//N
            if groups[group] < 4:
                cuts.append(index)
                groups[group] += 1
        progress["checked_rows"] = index+1
    need(mode == "strict_root_feasibility" or kappa == 0, "primary_root_weak_relaxation_only")
    progress.update(violated_indices=bad, minimum_root_product=record(min_root))
    return cuts, bad, min_root


def construct(matrix, mode, work, reserve, emit, progress):
    need(mode in ("uniform_root", "strict_root_feasibility"), "fixed_problem_choice")
    limit = work.total(work.absolute(a) for a in matrix["R"][0])
    active, seen = [], set()
    progress.update(mode=mode, completed_scans=0, rounds=[])
    for iteration in range(ROUND_CAP):
        signature = tuple(active)
        if signature in seen:
            raise Incomplete("active_set_cycle")
        seen.add(signature)
        need(len(active) <= ACTIVE_CAP, "active_subproblem_cap")
        progress.update(active_indices=list(active), current_round=iteration, dictionary={})
        coefficients, rhs, objective = subproblem(matrix, active, mode, limit, work)
        point, dual, value, pivots = solve(coefficients, rhs, objective, work, reserve,
            lambda event: emit({"mode":mode, "round":iteration, "dictionary":event}),
            progress["dictionary"])
        z = tuple(work.sub(point[j], point[D+j]) for j in range(D))
        kappa = point[2*D] if mode == "strict_root_feasibility" else ZERO
        need(all(work.absolute(a) <= ONE for a in z) and 0 <= kappa <= limit,
             "same_infinity_box_and_kappa_bound")
        progress["scan"] = {}
        cuts, bad, minimum = scan(matrix, z, kappa, mode, work, progress["scan"])
        weights = [(index, dual[i]) for i,index in enumerate(active) if dual[i] > 0]
        need(all(a >= 0 for a in dual) and len(weights) <= len(objective),
             "nonnegative_sparse_constraint_dual")
        report = {"round":iteration, "active_indices":list(active), "pivots":pivots,
                  "objective":record(value), "checked_rows":TOTAL, "violated_indices":bad}
        progress["rounds"].append(report)
        progress["completed_scans"] += 1
        emit({"mode":mode, "round_complete":report, "arithmetic":work.report()})
        if not bad:
            work.checkpoint()
            return {"schema":"hepta.robust-vertex-LP.proposal.v1",
                "complete":True, "mode":mode, "seed":matrix["seed"],
                "epsilon":[1,512], "eta":5, "dimension":D,
                "box_norm":"infinity", "direction_radius":[1,1],
                "future_physical_radius":[1,16], "future_t_k":list(range(8)),
                "uniform_root_objective_unchanged":True,
                "mean_equalities_added":False, "all_constraint_rows":TOTAL,
                "point":[record(a) for a in z], "kappa":record(kappa), "K":record(limit),
                "claimed_value":record(value),
                "dual":[{"row_index":i,"weight":record(a)} for i,a in weights],
                "minimum_root_product":record(minimum),
                "independent_verification_required":True,
                "actual_qplus_gradient_claimed":False,
                "new_model_calls":0, "new_AD_calls":0, "endpoint_evaluated":False}
        following = sorted({i for i,a in weights} | set(cuts))
        need(set(cuts)-set(active), "exact_scan_cannot_violate_an_active_row")
        need(len(following) <= ACTIVE_CAP, "bounded_support_compression")
        active = following
    raise Incomplete("constraint_generation_round_cap")


def propose(records, identifiers, coordinate_order, mode, checkpoint, reserve, emit, state):
    """Caller owns immutable input pins, durable reservations/output and process caps.
    This core does not read data, launch processes, form F64 candidates or dispatch a second mode.
    """
    need(callable(checkpoint) and callable(reserve) and callable(emit)
         and type(state) is dict and not state, "fresh_observation_and_callbacks")
    work = Work(checkpoint, "proposal")
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    answer = None
    try:
        state.update(status="admitting", complete=False)
        matrix = admit(records, identifiers, coordinate_order, work, state)
        state["input_seed"] = matrix["seed"]
        state["proposal"] = {}
        answer = construct(matrix, mode, work, reserve, emit, state["proposal"])
        checkpoint()
        state.update(status="complete_proposal_unverified", complete=True)
    except BaseException as error:
        state.update(status="unresolved_incomplete", complete=False,
                     failure={"type":type(error).__name__,"message":str(error)})
        raise
    finally:
        state.update(arithmetic=work.report(), wall_ns=time.perf_counter_ns()-wall,
                     cpu_ns=time.process_time_ns()-cpu)
    answer["observation"] = dict(state)
    return answer
