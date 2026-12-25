"""Independent rational interval checks; never imports NumPy or a proposal solver."""
from fractions import Fraction as F
import math
import time
from vertex_lp_work import Work, ZERO, ONE, need, record, Incomplete
from vertex_lp_fields import D, HARD, TOTAL, admit, row
from vertex_lp_check import same

PRECISION, REPAIR_BITS = 160, 20
GRID = 1 << PRECISION


class Bounds(Work):
    def __init__(self,checkpoint):
        super().__init__(checkpoint,"independent_dyadic_vertex_bounds")
        self.term_products = self.floor_divisions = self.integer_shifts = 0
        self.maximum_integer_bits = 0

    def integer(self,value):
        bits = abs(value).bit_length()
        self.maximum_integer_bits = max(self.maximum_integer_bits,bits)
        if bits > 32768:
            raise Incomplete("directed_integer_32768_bit_cap")
        return value

    def product(self,a,b):
        self.term_products += 1
        value = self.mul(a,b)
        self.integer_shifts += 1
        numerator = self.integer(value.numerator << PRECISION)
        self.floor_divisions += 1
        low,remainder = divmod(numerator,value.denominator)
        high = self.integer(low + int(remainder != 0))
        return self.checked(F(low,GRID)),self.checked(F(high,GRID))

    def interval_dot(self,left,right):
        need(len(left)==len(right),"bounded_interval_dot_shape")
        low,high = ZERO,ZERO
        for a,b in zip(left,right,strict=True):
            lo,hi = self.product(a,b)
            low,high = self.add(low,lo),self.add(high,hi)
        return low,high

    def bound_report(self):
        return dict(self.report(),precision_bits=PRECISION,term_products=self.term_products,
            integer_shifts_attempted=self.integer_shifts,floor_divisions_attempted=self.floor_divisions,
            maximum_checked_integer_bits=self.maximum_integer_bits,
            integer_operations_scope="Product numerator shifts, floor divmod and ceil correction; "
                                     "not every Python integer operation.")


def finite_word(text,work):
    need(type(text) is str and len(text)<=80,"bounded_numeric_binary64_word")
    value = float.fromhex(text)
    need(math.isfinite(value) and value.hex()==text,"canonical_finite_numeric_word")
    return work.checked(F.from_float(value))


def input_proposal(saved,mode,seed,work):
    if saved is None:
        return None
    fixed = dict(schema="hepta.robust-vertex.numeric-proposal.v1",mode=mode,seed=seed,
        complete=True,epsilon=[1,512],eta=5,dimension=D,box_norm="infinity",
        direction_radius=[1,1],future_physical_radius=[1,16],future_t_k=list(range(8)),
        uniform_root_objective_unchanged=True,mean_equalities_added=False,
        exact_feasibility_or_optimality_claimed=False,actual_endpoint_evaluated=False,
        new_model_calls=0,new_AD_calls=0,
        auxiliary_strict_hard_rows_only_sufficient=mode=="strict_interior")
    need(type(saved) is dict and all(k in saved and same(saved[k],v) for k,v in fixed.items()),
         "same_untrusted_numeric_proposal_scope")
    need(type(saved.get("point_hex")) is list and len(saved["point_hex"])==D,
         "complete_96_numeric_coordinates")
    point = tuple(finite_word(v,work) for v in saved["point_hex"])
    need(max(abs(v) for v in point)<=ONE,"exact_numeric_point_in_original_box")
    return point


def scan(matrix,point,work):
    hard,roots = [],[]
    for index in range(TOTAL):
        work.checkpoint()
        value = work.interval_dot(row(matrix,index),point)
        (hard if index < HARD else roots).append(value)
    objective = work.interval_dot(matrix["g"],point)
    bad_hard = [i for i,value in enumerate(hard) if value[1]>0]
    bad_roots = [i for i,value in enumerate(roots) if value[0]<=0]
    return dict(hard=hard,roots=roots,g=objective,
        qualified=not bad_hard and not bad_roots and objective[0]>0,
        hard_upper_positive_indices=bad_hard,root_lower_nonpositive_indices=bad_roots)


def upper_bound(matrix,primary,work):
    raw = [] if primary is None else primary.get("dual")
    need(type(raw) is list and len(raw)<=256,"bounded_dyadic_dual")
    residual = [work.product(a,ONE) for a in matrix["g"]]
    previous = -1
    for item in raw:
        need(type(item) is dict and set(item)=={"row_index","weight_hex"}
             and type(item["row_index"]) is int
             and previous<item["row_index"]<TOTAL,"ordered_original_dual_indices")
        index = previous = item["row_index"]
        weight = finite_word(item["weight_hex"],work)
        need(weight>=0,"exact_nonnegative_dual_multiplier")
        for j,a in enumerate(row(matrix,index)):
            lo,hi = work.product(a,weight)
            old_lo,old_hi = residual[j]
            residual[j] = ((work.sub(old_lo,hi),work.sub(old_hi,lo)) if index<HARD else
                           (work.add(old_lo,lo),work.add(old_hi,hi)))
    bound = ZERO
    for lo,hi in residual:
        bound = work.add(bound,work.checked(max(abs(lo),abs(hi))))
    return bound,residual


def repair_alpha(primary,interior,work):
    # Each bound is for the original exact rational dot product.
    if primary["g"][0] <= interior["g"][1]:
        return ZERO,"primary_uniform_advantage_not_certified"
    limit = ONE
    good_i = [-v[1] for v in interior["hard"]]+[v[0] for v in interior["roots"]]+[interior["g"][0]]
    good_p = [-v[1] for v in primary["hard"]]+[v[0] for v in primary["roots"]]+[primary["g"][0]]
    for a,b in zip(good_i,good_p,strict=True):
        need(a>=0,"certified_interior_one_sided_slacks")
        if b < 0:
            limit = min(limit,work.div(a,work.sub(a,b)))
    if limit==0:
        return ZERO,"only_certified_interior_endpoint_from_current_bounds"
    value = work.mul(limit,work.checked(F(1<<REPAIR_BITS)))
    work.floor_divisions += 1
    ceiling = -((-value.numerator)//value.denominator)
    numerator = max(0,ceiling-1)
    alpha = work.checked(F(numerator,1<<REPAIR_BITS))
    need(0<=alpha<limit<=1,"fixed_dyadic_interior_repair_coefficient")
    return alpha,"largest_grid_point_strictly_below_certified_segment_limit"


def pair_record(value):
    return dict(lo=record(value[0]),hi=record(value[1]))


def scan_summary(role,value):
    return dict(role=role,checked_rows=TOTAL,qualified=value["qualified"],
        hard_upper_positive_indices=list(value["hard_upper_positive_indices"]),
        root_lower_nonpositive_indices=list(value["root_lower_nonpositive_indices"]),
        maximum_hard_upper=record(max(v[1] for v in value["hard"])),
        minimum_root_lower=record(min(v[0] for v in value["roots"])),
        uniform_root=pair_record(value["g"]))


def verify(records,identifiers,coordinate_order,primary,interior,checkpoint,state):
    need(callable(checkpoint) and type(state) is dict and not state,
         "fresh_independent_numeric_checker_observation")
    work = Bounds(checkpoint)
    wall,cpu = time.perf_counter_ns(),time.process_time_ns()
    try:
        matrix = admit(records,identifiers,coordinate_order,work,state)
        p = input_proposal(primary,"uniform_root",matrix["seed"],work)
        q = input_proposal(interior,"strict_interior",matrix["seed"],work)
        state.update(scans=[],complete=False)
        P = Q = chosen = chosen_scan = None
        if p is not None:
            P = scan(matrix,p,work)
            state["scans"].append(scan_summary("primary",P))
        if q is not None:
            Q = scan(matrix,q,work)
            state["scans"].append(scan_summary("interior",Q))
        alpha,selection = None,"no_certified_positive_witness"
        if P is not None and P["qualified"]:
            chosen,chosen_scan,alpha,selection = p,P,ONE,"primary_certified"
        elif Q is not None and Q["qualified"]:
            chosen,chosen_scan,alpha,selection = q,Q,ZERO,"interior_certified_only"
            if P is not None:
                alpha,selection = repair_alpha(P,Q,work)
                if alpha>0:
                    complement = work.sub(ONE,alpha)
                    mixed = tuple(work.add(work.mul(alpha,a),work.mul(complement,b))
                                  for a,b in zip(p,q,strict=True))
                    need(max(abs(v) for v in mixed)<=ONE,"exact_repair_stays_in_original_box")
                    M = scan(matrix,mixed,work)
                    state["scans"].append(scan_summary("repaired",M))
                    if M["qualified"]:
                        chosen,chosen_scan = mixed,M
                    else:
                        alpha,selection = ZERO,"repaired_bounds_unresolved_keep_certified_interior"

        upper,residual = upper_bound(matrix,primary,work)
        zero_roots = [i for i,a in enumerate(matrix["R"]) if all(v==0 for v in a)]
        status = "no_positive_witness_certified_not_infeasibility"
        lower,gap = None,None
        if chosen is not None:
            lower = chosen_scan["g"][0]
            need(lower>0 and lower<=upper,"certified_positive_lower_and_dual_upper")
            gap = work.sub(upper,lower)
            status = ("exact_closed_optimum_and_strict_witness" if gap==0 else
                      "positive_strict_reference_witness_with_gap_bound")
        elif upper==0:
            status = "zero_uniform_closed_optimum_certified"
        elif zero_roots:
            status = "zero_root_row_excludes_all_root_strict_reference_direction"
        checkpoint()
        state.update(complete=True,status=status)
        return dict(schema="hepta.robust-vertex.dyadic-bounds.v1",complete=True,seed=matrix["seed"],
            status=status,positive_direction_verified=chosen is not None,selection=selection,observation=state,
            point=None if chosen is None else [record(v) for v in chosen],
            alpha=None if alpha is None else record(alpha),repair_grid_bits=REPAIR_BITS,
            uniform_root_lower=None if lower is None else record(lower),closed_root_upper=record(upper),
            objective_gap_upper=None if gap is None else record(gap),
            full_candidate_scans_completed=len(state["scans"]),
            verified_witness_all_2048_original_rows=chosen is not None,
            chosen_hard_bounds=None if chosen_scan is None else [pair_record(v) for v in chosen_scan["hard"]],
            chosen_root_bounds=None if chosen_scan is None else [pair_record(v) for v in chosen_scan["roots"]],
            chosen_uniform_bounds=None if chosen_scan is None else pair_record(chosen_scan["g"]),
            original_dual_residual_bounds=[pair_record(v) for v in residual],zero_root_indices=zero_roots,
            epsilon=[1,512],eta=5,box_norm="infinity",direction_radius=[1,1],
            future_physical_radius=[1,16],future_t_k=list(range(8)),
            original_rational_rows_preserved=True,proof_interval_precision_bits=PRECISION,
            proof_uses_exact_integer_floor_and_ceil=True,float_tolerance_used_for_acceptance=False,
            numerical_failure_is_not_infeasibility=True,actual_endpoints_evaluated=False,
            actual_qplus_derivatives_claimed=False,new_model_calls=0,new_AD_calls=0,new_LP_solves=0)
    except BaseException as error:
        state.update(complete=False,status="unresolved_incomplete",
            failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        state.update(arithmetic=work.bound_report(),wall_ns=time.perf_counter_ns()-wall,
                     cpu_ns=time.process_time_ns()-cpu)
