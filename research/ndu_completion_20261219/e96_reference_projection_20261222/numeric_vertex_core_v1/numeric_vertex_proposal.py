"""Fixed NumPy proposal only. No rational dictionary, no model, no acceptance."""
from fractions import Fraction as F
import math
import time
import numpy as np
from vertex_lp_work import Work, need
from vertex_lp_fields import D, HARD, TOTAL, admit
from numeric_vertex_work import FloatWork, NumericalUnresolved, solve, TOL, ROUND_CAP, ACTIVE_CAP


def exponent(values):
    maximum = max(abs(v) for v in values)
    if maximum == 0:
        return 0
    n, d = maximum.numerator, maximum.denominator
    e = n.bit_length()-d.bit_length()
    larger = n > (d << e) if e >= 0 else (n << -e) > d
    if larger:
        e += 1
    return e


def scaled(values, exact, floating):
    e, result = exponent(values), []
    for value in values:
        exact.checkpoint()
        n, d = value.numerator, value.denominator
        normalized = exact.checked(F(n,d << e) if e >= 0 else F(n << -e,d))
        need(abs(normalized) <= 1,"positive_power_two_row_scaling")
        floating.conversions += 1
        number = float(normalized)
        floating.underflowed_coefficients += int(number == 0.0 and normalized != 0)
        result.append(number)
    return np.asarray(result,dtype=np.float64), e


def construct(matrix, mode, exact, floating, state):
    need(mode in ("uniform_root","strict_interior"),"predeclared_numeric_mode")
    rows, powers, original_indices = [], [], []
    for index, values in enumerate(matrix["H"]+matrix["R"]):
        numeric, power = scaled(values,exact,floating)
        sign = 1 if index < HARD else -1
        if mode == "strict_interior" and index < HARD and all(v == 0 for v in values):
            continue
        rows.append(sign*numeric);powers.append(power);original_indices.append(index)
    g, gpower = scaled(matrix["g"],exact,floating)
    if mode == "strict_interior":
        rows.append(-g);powers.append(gpower);original_indices.append(TOTAL)
    normals = np.asarray(rows,dtype=np.float64)
    count, n = len(rows), 2*D+int(mode == "strict_interior")
    active, point, dual, last_state = [], None, None, None
    state.update(mode=mode,complete=False,rounds=[],all_exact_acceptance_deferred=True)
    for iteration in range(ROUND_CAP):
        floating.checkpoint()
        if len(active) > ACTIVE_CAP:
            raise NumericalUnresolved("numeric_active_constraint_cap")
        m = len(active)+2*D+int(mode == "strict_interior")
        ticket = floating.reserve("assemble_subproblem",8*m*n+8*m+8*n,
                                  dict(round=iteration,active=len(active)))
        coefficients, rhs = np.zeros((m,n)), np.zeros(m)
        for local,index in enumerate(active):
            coefficients[local,:D] = normals[index]
            coefficients[local,D:2*D] = -normals[index]
            if mode == "strict_interior":
                coefficients[local,-1] = 1.0
        offset = len(active)
        coefficients[offset:offset+2*D,:2*D] = np.eye(2*D)
        rhs[offset:offset+2*D] = 1.0
        objective = np.zeros(n)
        if mode == "strict_interior":
            coefficients[-1,-1], rhs[-1], objective[-1] = 1.0, float(D), 1.0
        else:
            objective[:D], objective[D:] = g, -g
        floating.finish(ticket)
        last_state = dict(round=iteration,active_original_indices=[original_indices[i] for i in active])
        state["rounds"].append(last_state)
        point, dual = solve(coefficients,rhs,objective,floating,last_state)
        ticket = floating.reserve("complete_numeric_scan",4*count*D+12*count+8*D,
                                  dict(rows=count,round=iteration))
        raw_z = point[:D]-point[D:2*D]
        z = np.clip(raw_z,-1.0,1.0)
        kappa = float(point[-1]) if mode == "strict_interior" else 0.0
        violations = normals @ z + kappa
        floating.finite(z,violations)
        floating.full_scans += 1
        failed = np.flatnonzero(violations > 32*TOL)
        additions = []
        for group in range(5):
            found = [int(i) for i in failed if original_indices[int(i)]//512 == group
                     and int(i) not in active]
            additions.extend(found[:4])
        last_state.update(numeric_kappa_hex=kappa.hex(),numeric_failed_rows=len(failed),
            maximum_numeric_violation_hex=float(np.max(violations)).hex(),
            newly_added_original_indices=[original_indices[i] for i in additions])
        floating.finish(ticket)
        if not len(failed):
            break
        if not additions:
            raise NumericalUnresolved("numeric_existing_row_violation_unresolved")
        active.extend(additions)
    else:
        raise NumericalUnresolved("numeric_constraint_round_cap")
    multipliers, dual_status = [], "not_requested_for_auxiliary"
    if mode == "uniform_root":
        dual_status = "clipped_nonnegative_binary64_original_units"
        try:
            for local,index in enumerate(active):
                floating.checkpoint()
                number = max(0.0,float(dual[local]))
                floating.dual_conversions_attempted += 1
                value = math.ldexp(number,gpower-powers[index])
                if not math.isfinite(value):
                    raise OverflowError("nonfinite_original_dual_units")
                floating.dual_conversions_returned += 1
                if value > 0.0:
                    multipliers.append(dict(row_index=original_indices[index],weight_hex=value.hex()))
        except OverflowError:
            multipliers, dual_status = [], "zero_dual_fallback_after_numeric_conversion_overflow"
    multipliers.sort(key=lambda item:item["row_index"])
    state.update(complete=True,numerical_status="all_numeric_rows_within_proposal_tolerance")
    return dict(schema="hepta.robust-vertex.numeric-proposal.v1",mode=mode,seed=matrix["seed"],
        complete=True,point_hex=[float(v).hex() for v in z],
        unclipped_point_hex=[float(v).hex() for v in raw_z],
        clipped_coordinates=int(np.count_nonzero(raw_z != z)),
        numeric_kappa_hex=kappa.hex(),dual=multipliers,dual_status=dual_status,
        epsilon=[1,512],eta=5,dimension=D,box_norm="infinity",direction_radius=[1,1],
        future_physical_radius=[1,16],future_t_k=list(range(8)),
        uniform_root_objective_unchanged=True,mean_equalities_added=False,
        numeric_feasibility_tolerance_hex=(32*TOL).hex(),
        auxiliary_strict_hard_rows_only_sufficient=mode=="strict_interior",
        exact_feasibility_or_optimality_claimed=False,actual_endpoint_evaluated=False,
        new_model_calls=0,new_AD_calls=0)


def propose(records,identifiers,coordinate_order,mode,checkpoint,observation):
    need(callable(checkpoint) and type(observation) is dict and not observation,
         "fresh_numeric_proposal_observation")
    exact, floating = Work(checkpoint,"numeric_source_conversion"), FloatWork(checkpoint)
    wall,cpu = time.perf_counter_ns(),time.process_time_ns()
    try:
        matrix = admit(records,identifiers,coordinate_order,exact,observation)
        observation["numerical"] = {}
        answer = construct(matrix,mode,exact,floating,observation["numerical"])
        checkpoint()
        observation.update(complete=True,status="untrusted_numeric_proposal_saved_for_independent_check")
        answer["observation"] = observation
        return answer
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
            failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        observation.update(exact_conversion_work=exact.report(),float_work=floating.report(),
            wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)
