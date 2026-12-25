"""Independent exact equations; never imports proposal or dictionary or runs a pivot."""
import time
from vertex_lp_work import ZERO, ONE, RETURN_BITS, Work, need, record
from vertex_lp_fields import D, HARD, TOTAL, admit, row


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) in (list, tuple):
        return len(a) == len(b) and all(same(x,y) for x,y in zip(a,b,strict=True))
    return a == b


def equations(matrix, saved, work, state):
    mode = saved.get("mode")
    need(mode in ("uniform_root", "strict_root_feasibility"), "fixed_mode")
    fixed = {"schema":"hepta.robust-vertex-LP.proposal.v1", "complete":True,
        "mode":mode, "seed":matrix["seed"], "epsilon":[1,512], "eta":5, "dimension":D,
        "box_norm":"infinity", "direction_radius":[1,1], "future_physical_radius":[1,16],
        "future_t_k":list(range(8)), "uniform_root_objective_unchanged":True,
        "mean_equalities_added":False, "all_constraint_rows":TOTAL,
        "independent_verification_required":True, "actual_qplus_gradient_claimed":False,
        "new_model_calls":0, "new_AD_calls":0, "endpoint_evaluated":False}
    changing = {"point","kappa","K","claimed_value","dual","minimum_root_product","observation"}
    need(type(saved) is dict and set(saved) == set(fixed) | changing
         and all(same(saved[k], v) for k,v in fixed.items())
         and type(saved["observation"]) is dict, "complete_scoped_proposal_fields")
    need(type(saved["point"]) is list and len(saved["point"]) == D, "complete_point")
    point = tuple(work.read(a, RETURN_BITS) for a in saved["point"])
    kappa, limit, claimed, reported_minimum = (
        work.read(saved[k], RETURN_BITS) for k in ("kappa","K","claimed_value","minimum_root_product"))
    exact_limit = work.total(work.absolute(a) for a in matrix["R"][0])
    need(limit == exact_limit and 0 <= kappa <= limit
         and (mode == "strict_root_feasibility" or kappa == 0), "same_exact_kappa_problem")
    norm = max(work.absolute(a) for a in point)
    need(norm <= ONE, "same_infinity_unit_box")
    hard, roots = [], []
    state["checked_rows"] = 0
    for index in range(TOTAL):
        work.checkpoint()
        value = work.dot(row(matrix,index), point)
        (hard if index < HARD else roots).append(value)
        state["checked_rows"] = index+1
    need(all(a <= 0 for a in hard) and all(a >= kappa for a in roots),
         "all_2048_primal_inequalities_exact")
    root_value, minimum = work.dot(matrix["g"], point), min(roots)
    need(minimum == reported_minimum, "reported_root_minimum_exact")
    raw_dual = saved["dual"]
    need(type(raw_dual) is list and len(raw_dual) <= 193, "bounded_sparse_dual")
    residual = list(matrix["g"]) if mode == "uniform_root" else [ZERO]*D
    indices, weights, root_weight_sum = [], [], ZERO
    for item in raw_dual:
        need(type(item) is dict and set(item) == {"row_index","weight"}
             and type(item["row_index"]) is int and 0 <= item["row_index"] < TOTAL,
             "full_matrix_dual_index")
        index, weight = item["row_index"], work.read(item["weight"], RETURN_BITS)
        need(weight > 0 and (not indices or index > indices[-1]),
             "canonical_positive_sparse_dual")
        indices.append(index)
        weights.append(weight)
        normal = row(matrix,index)
        for j,a in enumerate(normal):
            product = work.mul(weight,a)
            residual[j] = (work.sub(residual[j],product) if index < HARD
                           else work.add(residual[j],product))
        if index >= HARD:
            root_weight_sum = work.add(root_weight_sum,weight)
    upper = work.total(work.absolute(a) for a in residual)
    if mode == "strict_root_feasibility":
        slack = max(work.sub(ONE,root_weight_sum),ZERO)
        upper = work.add(upper,work.mul(limit,slack))
    lower = root_value if mode == "uniform_root" else kappa
    need(lower == claimed == upper and lower >= 0, "independent_exact_primal_dual_equality")
    if lower > 0:
        need(norm == ONE, "positive_homogeneous_optimum_has_full_infinity_norm")
    strict = minimum > 0
    positive = root_value > 0 and strict
    if mode == "uniform_root":
        status = ("zero_uniform_root_optimum" if lower == 0 else
                  "root_optimum_with_strict_root_rows" if strict else
                  "closed_root_optimum_strict_rows_unresolved")
    else:
        if kappa == 0:
            need((limit == 0 and all(a == 0 for a in matrix["R"][0])) or
                 (limit > 0 and all(a == 0 for a in residual) and root_weight_sum >= ONE),
                 "exact_no_all_root_strict_direction_argument")
            status = "no_all_root_strict_reference_direction"
        else:
            status = ("positive_strict_root_feasibility_witness" if positive else
                      "strict_root_rows_but_uniform_objective_nonpositive")
    work.checkpoint()
    return {"schema":"hepta.robust-vertex-LP.check.v1", "complete":True, "passed":True,
        "mode":mode, "seed":matrix["seed"], "status":status,
        "positive_direction_verified":positive, "uniform_root_value":record(root_value),
        "problem_value":record(lower), "dual_upper":record(upper), "norm_inf":record(norm),
        "minimum_root_product":record(minimum), "kappa":record(kappa), "K":record(limit),
        "hard_products":[record(a) for a in hard], "root_products":[record(a) for a in roots],
        "dual_residual":[record(a) for a in residual], "root_dual_weight_sum":record(root_weight_sum),
        "all_2048_rows_checked":True, "real_qplus_or_global_NDU_improvement_proved":False,
        "all_dynamic_states_or_unexposed_data_checked":False,
        "new_model_calls":0, "new_AD_calls":0, "new_LP_solves":0,
        "producer_cost_replayed":False}


def verify(records, identifiers, coordinate_order, saved, checkpoint, state):
    need(callable(checkpoint) and type(state) is dict and not state, "fresh_checker_observation")
    work = Work(checkpoint,"independent_equation_verifier")
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    answer = None
    try:
        state.update(status="admitting",complete=False)
        matrix = admit(records,identifiers,coordinate_order,work,state)
        answer = equations(matrix,saved,work,state)
        checkpoint()
        state.update(status=answer["status"],complete=True)
    except BaseException as error:
        state.update(status="unresolved_incomplete",complete=False,
            failure={"type":type(error).__name__,"message":str(error)})
        raise
    finally:
        state.update(arithmetic=work.report(),wall_ns=time.perf_counter_ns()-wall,
                     cpu_ns=time.process_time_ns()-cpu)
    answer["observation"] = dict(state)
    return answer
