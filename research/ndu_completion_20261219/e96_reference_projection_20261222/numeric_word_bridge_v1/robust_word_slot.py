"""Conditional F64 word bridge; no LP/model/AD/IO/dispatch."""
from fractions import Fraction as F
import hashlib
import math
import struct
import time
from types import MappingProxyType
from vertex_lp_work import ZERO, ONE, need, record, Incomplete
from vertex_lp_fields import D, HARD, TOTAL, ORDER, admit, row
from vertex_lp_check import same
from dyadic_vertex_check import Bounds, pair_record
from strict_slots import word, nearest

SCHEMA = "hepta.e96.robust-vertex.word-slot.v1"
RADIUS = F(1,16)


class WordWork(Bounds):
    def __init__(self,checkpoint):
        super().__init__(checkpoint)
        self.word_calls = {k:0 for k in ("round_attempted","round_returned",
            "nearest_attempted","nearest_returned","inward_attempted","inward_returned")}
        self.partial_words = dict(rounded=[],proposed=[],inward=[])
        self.lcm_attempted = self.lcm_returned = 0


def prepare_matrix(records,identifiers,coordinate_order,checkpoint,observation):
    need(callable(checkpoint) and type(observation) is dict and not observation,
         "fresh_word_matrix_observation")
    work = WordWork(checkpoint)
    wall,cpu = time.perf_counter_ns(),time.process_time_ns()
    try:
        need(__debug__,"unoptimized_word_bridge")
        matrix = admit(records,identifiers,coordinate_order,work,observation)
        common = 1
        for value in matrix["g"]:
            need(max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=4096,
                 "word_exact_root_coefficient_profile")
            work.lcm_attempted += 1
            common = work.integer(math.lcm(common,value.denominator))
            work.lcm_returned += 1
            if common.bit_length()>16384:
                raise Incomplete("word_root_common_denominator_profile_not_admitted")
        matrix["root_denominator_bits"] = common.bit_length()
        checkpoint()
        observation.update(complete=True,status="full_matrix_prepared",
            root_coefficient_bits_cap=4096,root_common_denominator_bits=common.bit_length())
        return MappingProxyType(matrix)
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
            failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        observation.update(arithmetic=work.bound_report(),lcm_attempted=work.lcm_attempted,
            lcm_returned=work.lcm_returned,wall_ns=time.perf_counter_ns()-wall,
            cpu_ns=time.process_time_ns()-cpu)


def digest(values):
    return hashlib.sha256(struct.pack("<"+str(len(values))+"d",*values)).hexdigest()


def inputs(matrix,original,checked,k,work):
    need(type(matrix) is MappingProxyType and tuple(matrix["coordinate_order"])==ORDER
         and len(matrix["g"])==D and len(matrix["H"])==HARD and len(matrix["R"])==512
         and type(k) is int and 0<=k<8,"prepared_fixed_matrix_and_step")
    fixed = dict(schema="hepta.robust-vertex.dyadic-bounds.v1",complete=True,seed=matrix["seed"],
        positive_direction_verified=True,verified_witness_all_2048_original_rows=True,
        epsilon=[1,512],eta=5,box_norm="infinity",direction_radius=[1,1],
        future_physical_radius=[1,16],future_t_k=list(range(8)),
        original_rational_rows_preserved=True,proof_interval_precision_bits=160,
        proof_uses_exact_integer_floor_and_ceil=True,float_tolerance_used_for_acceptance=False,
        actual_endpoints_evaluated=False,actual_qplus_derivatives_claimed=False,
        new_model_calls=0,new_AD_calls=0,new_LP_solves=0)
    need(type(checked) is dict and all(key in checked and same(checked[key],value)
         for key,value in fixed.items()) and checked.get("status") in
         ("positive_strict_reference_witness_with_gap_bound","exact_closed_optimum_and_strict_witness"),
         "same_saved_positive_dyadic_witness_header")
    need(type(checked.get("point")) is list and len(checked["point"])==D,"complete_96_witness")
    point = tuple(work.read(value) for value in checked["point"])
    need(any(point) and max(abs(value) for value in point)<=ONE
         and all(value.denominator&(value.denominator-1)==0
                 and value.denominator.bit_length()<=1095 for value in point),
         "same_nonzero_dyadic_box_direction")
    need(type(original) is dict and type(original.get("seed")) is int
         and original["seed"]==matrix["seed"] and same(original.get("parameter_changes"),0)
         and same(original.get("new_model_calls"),0),"same_original_WORDS_record")
    old = []
    for prefix,width in (("old",64),("new",32)):
        texts,role = original[prefix+"_bias_hex"],original[prefix+"_role"]
        need(type(texts) is list and len(texts)==width and same(role["shape"],[width])
             and role["dtype"]=="torch.float64","same_original_two_bias_roles")
        values = tuple(word(value,work) for value in texts)
        need(digest([value[0] for value in values])==role["sha256"],
             "original_role_word_SHA")
        old.extend(values)
    return point,tuple(old),work.checked(F(1,1<<k)),work.checked(F(1,16<<k))

def build_words(old,point,radius,work,saved):
    rounded,proposed,inward = (work.partial_words[k] for k in ("rounded","proposed","inward"))
    if saved is not None:
        need(type(saved) is dict and type(saved.get("rounded_bias_hex")) is list
             and len(saved["rounded_bias_hex"])==D,"all_saved_96_rounded_words")
    for j,(pair,direction) in enumerate(zip(old,point,strict=True)):
        work.checkpoint()
        original,exact = pair
        if direction==0:
            value = original
            if saved is not None:
                need(saved["rounded_bias_hex"][j]==original.hex(),"copy_original_zero_direction_bits")
        else:
            target = work.add(exact,work.mul(radius,direction))
            if saved is None:
                work.word_calls["round_attempted"] += 1
                value = float(target)
                work.word_calls["round_returned"] += 1
                need(math.isfinite(value),"finite_once_rounded_word")
            else:
                value,unused = word(saved["rounded_bias_hex"][j],work)
                work.word_calls["nearest_attempted"] += 1
                nearest(target,value,work)
                work.word_calls["nearest_returned"] += 1
        rounded.append(value.hex())
        step = work.sub(work.checked(F.from_float(value)),exact)
        if abs(step)>radius:
            work.word_calls["inward_attempted"] += 1
            value = math.nextafter(value,original)
            work.word_calls["inward_returned"] += 1
            inward.append(j)
        proposed.append(value.hex())
    return rounded,proposed,inward


def metrics(matrix,point,old,k,t,radius,rounded,proposed,inward,work):
    steps = tuple(work.sub(word(value,work)[1],before[1])
                  for value,before in zip(proposed,old,strict=True))
    need(all(abs(value)<=radius for value in steps),"actual_stored_96_radius")
    hard,roots = [],[]
    for index in range(TOTAL):
        work.checkpoint()
        value = work.interval_dot(row(matrix,index),steps)
        (hard if index<HARD else roots).append(value)
    prediction = work.dot(matrix["g"],steps)
    threshold = work.div(prediction,work.checked(F(4)))
    bad_hard = [i for i,value in enumerate(hard) if value[1]>0]
    bad_roots = [i for i,value in enumerate(roots) if value[0]<=0]
    qualified = not bad_hard and not bad_roots and prediction>0
    definitely_bad = any(value[0]>0 for value in hard) or any(value[1]<=0 for value in roots)
    status = ("word_reference_qualified" if qualified else "word_reference_rejected"
              if definitely_bad or prediction<=0 else "word_reference_bounds_unresolved")
    answer = dict(schema=SCHEMA,seed=matrix["seed"],k=k,scale=record(t),radius=record(radius),
        base_radius=record(RADIUS),coordinate_order=list(ORDER),input_ids=list(matrix["identifiers"]),
        epsilon=[1,512],eta=5,box_norm="infinity",direction_radius=[1,1],
        direction=[record(value) for value in point],rounded_bias_hex=list(rounded),
        actual_steps=[record(value) for value in steps],inward_adjustments=list(inward),
        changed_words=sum(a[0].hex()!=b for a,b in zip(old,proposed,strict=True)),
        actual_step_norm_inf=record(max(abs(value) for value in steps)),
        hard_bounds=[pair_record(value) for value in hard],
        root_bounds=[pair_record(value) for value in roots],
        hard_upper_positive_indices=bad_hard,root_lower_nonpositive_indices=bad_roots,
        root_reference_prediction=record(prediction),armijo_reference_threshold=record(threshold),
        qualified=qualified,status=status,reference_rows_checked=TOTAL,
        interval_precision_bits=160,all_original_rows_rechecked_on_actual_stored_step=True,
        full_witness_provenance_and_original_source_pins_required_externally=True,
        endpoint_evaluated=False,actual_robust_endpoint_evaluated=False,
        finite_grid_success_guaranteed=False,actual_qplus_gradient_claimed=False,
        unknown_remainder_bounds_filled=False,new_model_calls=0,new_AD_calls=0,new_LP_calls=0)
    for prefix,lo,hi in (("old",0,64),("new",64,96)):
        answer[prefix+"_original_bias_hex"] = [value[0].hex() for value in old[lo:hi]]
        answer[prefix+"_proposed_bias_hex"] = list(proposed[lo:hi])
        answer[prefix+"_candidate_bias_sha256"] = digest([float.fromhex(v) for v in proposed[lo:hi]])
    return answer


def run(matrix,original,checked,k,checkpoint,observation,saved=None):
    need(callable(checkpoint) and type(observation) is dict and not observation,
         "fresh_robust_word_observation")
    work = WordWork(checkpoint)
    wall,cpu = time.perf_counter_ns(),time.process_time_ns()
    try:
        need(__debug__,"unoptimized_word_bridge")
        point,old,t,radius = inputs(matrix,original,checked,k,work)
        rounded,proposed,inward = build_words(old,point,radius,work,saved)
        answer = metrics(matrix,point,old,k,t,radius,rounded,proposed,inward,work)
        if saved is not None:
            need(same(answer,saved),"all_saved_word_fields_and_bounds_exact_types")
        checkpoint()
        observation.update(complete=True,status="formed" if saved is None else "verified",
                           reference_status=answer["status"],qualified=answer["qualified"])
        return answer
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
                           failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        observation.update(arithmetic=work.bound_report(),word_calls=dict(work.word_calls),
            partial_words={k:list(v) for k,v in work.partial_words.items()},
            wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu)


def form(matrix,original,checked,k,checkpoint,observation):
    return run(matrix,original,checked,k,checkpoint,observation)


def verify(matrix,original,checked,k,saved,checkpoint,observation):
    return run(matrix,original,checked,k,checkpoint,observation,saved)["qualified"]
