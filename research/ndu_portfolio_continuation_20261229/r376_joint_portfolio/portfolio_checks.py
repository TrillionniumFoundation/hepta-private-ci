"""Independent saved algebra for finite portfolio runs; no optimizer import."""
from fractions import Fraction as Q
from independent_checks import verify as verify_risk, field, sign


def verify(case, report):
    checks = []
    def check(name, truth):
        checks.append({"name": name, "passed": bool(truth)})
    p = list(map(Q, case["p"]))
    x = [list(map(Q, row)) for row in case["quality"]]
    cost = list(map(Q, case["random_cost"]))
    beta, delta, kappa = map(Q, (case["beta"], case["delta"], case["kappa"]))
    n, m = len(p), len(case["initial"])
    means = [sum(p[i]*x[i][j] for i in range(n)) for j in range(m)]
    trace = sum(p[i]*(x[i][j]-means[j])**2 for i in range(n) for j in range(m))
    lipschitz = beta*trace+kappa
    check("problem_identity", report["problem"] == case)
    check("fixed_method_constants", report["risk_bits"] == 112 and report["grid_bits"] == 40
          and report["maximum_updates"] == 128 and Q(report["gap_tolerance"]) == Q(1,1<<20))
    check("lipschitz_bound", Q(report["lipschitz_upper"]) == lipschitz > 0)
    check("no_nominal_or_neural_training_claim", not report["nominal_law_changed"] and not report["whole_neural_network_optimized"]
          and not report["physical_cost_completeness_claim"])
    evaluations = report["evaluations"]
    check("bounded_evaluations", 1 <= len(evaluations) <= 129)
    reconstructed = []
    for index, row in enumerate(evaluations):
        prefix = "evaluation:" + str(index) + ":"
        a = list(map(Q, row["alpha"]))
        check(prefix+"feasible", len(a) == m and min(a) >= 0 and sum(a) == 1)
        check(prefix+"identity", row["index"] == index and row["status"] == "COMPLETE")
        y = [sum(x[i][j]*a[j] for j in range(m))-cost[i] for i in range(n)]
        check(prefix+"joint_net_readout", list(map(Q,row["y"])) == y)
        risk = row["risk"]
        h = Q(risk["radical_squared"])
        active = [i for i,q in enumerate(risk["q"]) if sign(field(q),h) > 0]
        mu = sum(pi*yi for pi,yi in zip(p,y))
        variance = sum(pi*(yi-mu)**2 for pi,yi in zip(p,y))
        free = all(beta*(yi-mu) <= 0 or beta*beta*(yi-mu)**2 <= 1+variance/delta for yi in y)
        inner_case = {"p":list(map(str,p)),"y":list(map(str,y)),"beta":str(beta),"delta":str(delta),
                      "bits":112,"expect":{"active":active,"equal_original":free}}
        inner = verify_risk(inner_case,risk)
        checks.extend({"name":prefix+"risk:"+r["label"],"passed":r["pass"]} for r in inner["predicates"])
        penalty = kappa*sum(ai*ai for ai in a)/2
        check(prefix+"fee", Q(row["quadratic_fee"]) == penalty)
        value = tuple(v-penalty for v in map(Q,risk["value"]["interval"]))
        check(prefix+"value_interval", tuple(map(Q,row["value_interval"])) == value)
        gradient = []
        for j in range(m):
            lower = upper = -kappa*a[j]
            for i in range(n):
                bounds = [x[i][j]*q for q in map(Q,risk["q"][i]["interval"])]
                lower += min(bounds)
                upper += max(bounds)
            gradient.append((lower,upper))
        check(prefix+"full_exposure_gradient", [tuple(map(Q,g)) for g in row["gradient_intervals"]] == gradient)
        gap = max(g[1] for g in gradient)-sum(ai*g[0] for ai,g in zip(a,gradient))
        check(prefix+"global_gap", Q(row["global_value_gap_upper"]) == gap >= 0)
        check(prefix+"distance_bound", Q(row["optimal_alpha_distance_squared_upper"]) == 2*gap/kappa)
        if "alpha" in case["expect"]:
            optimum = list(map(Q,case["expect"]["alpha"]))
            check(prefix+"known_optimizer_distance", sum((ai-bi)**2 for ai,bi in zip(a,optimum)) <= 2*gap/kappa)
        if "value" in case["expect"]:
            optimum_value = Q(case["expect"]["value"])
            va,vb = field(risk["value"])
            check(prefix+"known_optimal_value_upper", sign((va-penalty-optimum_value,vb),h) <= 0)
            check(prefix+"known_optimal_value_gap", optimum_value-value[0] <= gap+(value[1]-value[0]))
        reconstructed.append({"alpha":a,"gradient":gradient,"value":value,"gap":gap})
    check("initial_identity", reconstructed[0]["alpha"] == list(map(Q,case["initial"])) and report["initial_evaluation"] == 0)
    current, consumed, accepted_count = 0, 1, 0
    moves = report["moves"]
    check("bounded_moves", len(moves) <= 128)
    stopped = False
    for step, move in enumerate(moves):
        prefix = "move:" + str(step) + ":"
        old = reconstructed[current]
        check(prefix+"origin", not stopped and move["step"] == step and move["from_evaluation"] == current)
        check(prefix+"needed_update", old["gap"] > Q(1,1<<20))
        mids = [(g[0]+g[1])/2 for g in old["gradient"]]
        check(prefix+"gradient_midpoints", list(map(Q,move["gradient_midpoints"])) == mids)
        z = [ai+gi/lipschitz for ai,gi in zip(old["alpha"],mids)]
        check(prefix+"unprojected", list(map(Q,move["unprojected"])) == z)
        projected = list(map(Q,move["projected"]))
        positive = [j for j,v in enumerate(projected) if v > 0]
        check(prefix+"projection_feasible", len(projected) == m and min(projected) >= 0 and sum(projected) == 1 and bool(positive))
        multiplier = z[positive[0]]-projected[positive[0]]
        check(prefix+"projection_KKT", all((z[j]-projected[j] == multiplier) if projected[j] > 0 else z[j] <= multiplier for j in range(m)))
        proposed = list(map(Q,move["proposed"]))
        grid = 1 << 40
        check(prefix+"grid_feasible", len(proposed) == m and min(proposed) >= 0 and sum(proposed) == 1
              and all((v*grid).denominator == 1 for v in proposed)
              and max(abs(u-v) for u,v in zip(proposed,projected)) <= Q(1,grid))
        target, state = move["to_evaluation"], move["status"]
        last = step == len(moves)-1
        if state == "GRID_STALL_UNRESOLVED":
            check(prefix+"unevaluated_grid_stall", move["accepted"] is False and target is None
                  and proposed == old["alpha"] and "strict_value_gain_lower" not in move
                  and last and report["status"] == state)
            stopped = True
            continue
        valid_target = type(target) is int and target == consumed and 0 <= target < len(reconstructed)
        check(prefix+"next_evaluation", valid_target)
        if not valid_target:
            continue
        new = reconstructed[target]
        check(prefix+"candidate_identity", new["alpha"] == proposed and proposed != old["alpha"])
        gain = new["value"][0]-old["value"][1]
        check(prefix+"saved_value_gain", Q(move["strict_value_gain_lower"]) == gain)
        consumed += 1
        if state == "ACCEPTED_STRICT_VALUE_GAIN":
            check(prefix+"accepted_strict", move["accepted"] is True and gain > 0)
            accepted_count += 1
            current = target
        elif state == "VALUE_IMPROVEMENT_UNRESOLVED":
            check(prefix+"evaluated_rejection", move["accepted"] is False and gain <= 0
                  and last and report["status"] == state)
            stopped = True
        else:
            check(prefix+"known_move_status", False)
    check("all_evaluations_accounted", consumed == len(evaluations))
    check("final_identity", report["final_evaluation"] == current)
    check("all_accepted_updates_counted", report["accepted_updates"] == accepted_count
          == sum(move["accepted"] is True for move in moves))
    reached = reconstructed[current]["gap"] <= Q(1,1<<20)
    status = report["status"]
    check("gap_flag_consistent", report["global_value_gap_reached"] is reached)
    check("terminal_status_consistent",
          (status == "GLOBAL_GAP_REACHED" and reached and not stopped)
          or (status == "UPDATE_BUDGET_REACHED" and not reached and not stopped
              and len(moves) == accepted_count == 128)
          or (status in ("GRID_STALL_UNRESOLVED", "VALUE_IMPROVEMENT_UNRESOLVED")
              and not reached and stopped and bool(moves) and moves[-1]["status"] == status))
    check("finite_global_gap_achieved", status == "GLOBAL_GAP_REACHED" and reached)
    check("completed_risk_count", report["completed_risk_calls"] == len(evaluations))
    check("returned_root_count", report["returned_isqrt_calls"] == (0 if beta == 0 else len(evaluations)))
    failures = [row["name"] for row in checks if not row["passed"]]
    evidence_failures = [name for name in failures if name != "finite_global_gap_achieved"]
    return {"checks":checks,"check_count":len(checks),"failures":failures,"passed":not failures,
            "evidence_failures":evidence_failures,"mathematical_record_consistent":not evidence_failures,
            "global_gap_reached":reached,
            "new_optimizer_calls":0,"new_model_calls":0,"new_isqrt_calls":0,
            "scope":"saved exact finite joint-law risk KKT, projection KKT, feasible rounding, strict accepted gains and global gap"}
