"""Source-only E96 word kernel; caller retains original proof/IO/H admission.
No model/IO/LP/AD calls. Reuse original single-word RN-even verifier.
"""
from fractions import Fraction as F
import hashlib
import math
import struct
import time
from e96_sparse_budget import Book, inputs
from strict_slots import word, nearest
from backtrack_math import slot as original_slot
from margin_certificate import identical

RADIUS = F(1,16)
ROW_HEIGHTS = (110,112,104,3667)
G = 15535


class Work(Book):
    def __init__(self,purpose):
        super().__init__(purpose)
        self.word_calls={k:0 for k in ("round_attempted","round_returned","nearest_attempted",
                                      "nearest_returned","inward_attempted","inward_returned")}
        self.partial_words=dict(rounded=[],proposed=[],inward=[])

    def checked(self,value):
        return self.fraction("legacy_checked",lambda:value)


def record(value):
    return dict(numerator_hex=hex(value.numerator),denominator_hex=hex(value.denominator))


def read_record(value,work,cap=16384):
    work.need(type(value) is dict and set(value)=={"numerator_hex","denominator_hex"},
              "bounded_reference_record")
    n,d=value["numerator_hex"],value["denominator_hex"]
    work.need(type(n) is type(d) is str and len(n)<=8200 and len(d)<=8200,"bounded_reference_hex")
    n,d=int(n,16),int(d,16)
    work.need(max(abs(n).bit_length(),abs(d).bit_length())<=cap
              and hex(n)==value["numerator_hex"] and hex(d)==value["denominator_hex"],
              "canonical_reference_hex")
    return work.read([n,d])


def prepare(document,saved,checked,mapping,old_proposed,new_bias,role,work):
    B,b,zero,one=inputs(document,work)
    for row,height in zip([b,*B],ROW_HEIGHTS,strict=True):
        work.need(all(max(abs(v.numerator).bit_length(),v.denominator.bit_length())<=height
                      for v in row),"same_actual_E96_row_heights")
    work.need(saved["schema"]=="hepta.sparse-nullspace.result.v1"
              and checked["schema"]=="hepta.sparse-nullspace.check.v1"
              and saved["complete"] is True and saved["status"]=="positive" and saved["failure"] is None
              and checked["complete"] is checked["passed"] is True
              and checked["status"]=="positive" and checked["failure"] is None,
              "complete_positive_sparse_constructor_and_checker")
    work.need(mapping["complete"] is True and mapping["status"]=="mapped_only"
              and mapping["seed"]==old_proposed["seed"] and mapping["raw_units_preserved"] is True
              and mapping["rows_normalized"] is False,"same_seed_raw_mapping")
    cert=saved["certificate"]
    work.need(type(cert["z"]) is list and len(cert["z"])==32,"complete_sparse_z")
    z=tuple(work.read(v) for v in cert["z"])
    support=[j for j,v in enumerate(z) if v!=zero]
    work.need(1<=len(support)<=4 and max(abs(v) for v in z)==one
              and type(cert["verification"]["support"]) is list
              and all(type(j) is int for j in cert["verification"]["support"])
              and cert["verification"]["support"]==support,"sparse_unit_box_support")
    common=1
    for value in z:
        work.need(max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=G,
                  "proved_saved_z_height")
        common=math.lcm(common,value.denominator)
        work.need(common.bit_length()<=G,"proved_common_z_denominator")
    work.need(all(work.equal(work.dot(row,z,zero),zero) for row in B),"full_B_z_zero")
    gamma=work.dot(b,z,zero)
    work.need(work.greater(gamma,zero) and work.equal(gamma,work.read(checked["gamma"]))
              and work.equal(gamma,work.read(cert["verification"]["gamma"])),
              "same_positive_sparse_root_gamma")
    old=original_slot(old_proposed)
    k=old_proposed["k"]
    work.need(old_proposed["qualified"] is True and type(k) is int and 0<=k<8,
              "already_verified_positive_old_slot")
    t=work.checked(F(1,1<<k))
    work.need(read_record(old["scale"],work)==t,"same_original_eight_step_scale")
    p=tuple(read_record(v,work) for v in old["actual_signed_products"])
    margins=tuple(read_record(v,work) for v in old["required_signed_margins"])
    work.need(len(p)==len(margins)==4 and all(a>=m>zero for a,m in zip(p,margins)),
              "old_actual_half_margins")
    work.need(type(new_bias) is list and len(new_bias)==32
              and role["shape"]==[32] and role["dtype"]=="torch.float64",
              "original_new_bias_role")
    new=tuple(word(value,work) for value in new_bias)
    digest=hashlib.sha256(struct.pack("<32d",*[v[0] for v in new])).hexdigest()
    work.need(digest==role["sha256"],"same_STEP600_new_bias_words")
    work.need(type(old["original_bias_hex"]) is list and type(old["proposed_bias_hex"]) is list
              and len(old["original_bias_hex"])==len(old["proposed_bias_hex"])==64,
              "complete_preserved_old_words")
    old_values=tuple(word(v,work) for v in old["original_bias_hex"])
    old_values_after=tuple(word(v,work) for v in old["proposed_bias_hex"])
    radius=work.mul(t,RADIUS)
    actual_old=tuple(work.sub(v[1],u[1]) for u,v in zip(old_values,old_values_after,strict=True))
    work.need(all(abs(v)<=radius for v in actual_old)
              and [record(v) for v in actual_old]==old["actual_steps"],
              "preserved_old_actual_word_steps")
    work.need(hashlib.sha256(struct.pack("<64d",*[v[0] for v in old_values_after])).hexdigest()
              ==old["candidate_bias_sha256"],"same_old_candidate_SHA")
    return [b,*B],z,gamma,old,k,t,radius,p,margins,new,digest,support


def build_words(new,z,radius,work,saved=None):
    rounded,proposed,adjustments=(work.partial_words[k] for k in ("rounded","proposed","inward"))
    if saved is not None:
        work.need(type(saved.get("new_rounded_bias_hex")) is list
                  and type(saved.get("new_proposed_bias_hex")) is list
                  and len(saved["new_rounded_bias_hex"])==len(saved["new_proposed_bias_hex"])==32,
                  "complete_saved_new_words")
    for j,(pair,coordinate) in enumerate(zip(new,z,strict=True)):
        original,exact=pair
        if coordinate==0:
            value=original
            if saved is not None:
                work.need(saved["new_rounded_bias_hex"][j]==original.hex()
                          and saved["new_proposed_bias_hex"][j]==original.hex(),
                          "zero_coordinate_copies_all_original_bits")
        else:
            target=work.add(exact,work.mul(radius,coordinate))
            if saved is None:
                work.word_calls["round_attempted"]+=1
                value=float(target)
                work.word_calls["round_returned"]+=1
                work.need(math.isfinite(value),"finite_once_rounded_new_word")
            else:
                value,_=word(saved["new_rounded_bias_hex"][j],work)
                work.word_calls["nearest_attempted"]+=1
                nearest(target,value,work)
                work.word_calls["nearest_returned"]+=1
        rounded.append(value.hex())
        step=work.sub(work.checked(F.from_float(value)),exact)
        if abs(step)>radius:
            work.word_calls["inward_attempted"]+=1
            value=math.nextafter(value,original)
            work.word_calls["inward_returned"]+=1
            adjustments.append(j)
        proposed.append(value.hex())
    if saved is not None:
        work.need(proposed==saved["new_proposed_bias_hex"],"one_inward_step_only")
    return rounded,proposed,adjustments


def metrics(rows,z,gamma,old_proposed,old,k,t,radius,p,margins,new,original_digest,
            support,rounded,proposed,adjustments,work):
    zero=work.checked(F(0))
    steps=tuple(work.sub(word(v,work)[1],pair[1]) for v,pair in zip(proposed,new,strict=True))
    work.need(all(abs(v)<=radius for v in steps),"new_actual_scaled_box")
    work.need(all(proposed[j]==new[j][0].hex() for j in range(32) if j not in support),
              "actual_edits_stay_on_sparse_support")
    ideal=tuple(work.mul(radius,v) for v in z)
    errors=tuple(work.sub(a,b) for a,b in zip(steps,ideal,strict=True))
    delta=tuple(work.dot(row,steps,zero) for row in rows)
    ideal_products=(work.mul(radius,gamma),zero,zero,zero)
    error_products=tuple(work.dot(row,errors,zero) for row in rows)
    work.need(all(work.equal(v,work.add(a,b)) for v,a,b in
                  zip(delta,ideal_products,error_products,strict=True)),"exact_rounding_decomposition")
    full=tuple(work.add(a,b) for a,b in zip(p,delta,strict=True))
    epsilon=work.checked(max(abs(v) for v in errors))
    bounds=[]
    for row in rows:
        norm=zero
        for j in support:
            norm=work.add(norm,work.absolute(row[j]))
        bounds.append(work.mul(norm,epsilon))
    work.need(all(abs(v)<=bound for v,bound in zip(error_products,bounds,strict=True)),
              "exact_support_rounding_bound")
    names=("root_half_margin","quality_half_margin","negative_pixel_half_margin","negative_MAC_half_margin")
    gates={name:bool(v>=m) for name,v,m in zip(names,full,margins,strict=True)}
    survival=work.div(ideal_products[0],work.checked(F(2)))
    gates["new_block_half_root_survival"]=bool(delta[0]>=survival)
    digest=hashlib.sha256(struct.pack("<32d",*[float.fromhex(v) for v in proposed])).hexdigest()
    return dict(schema="hepta.e96.strict-plus-sparse.slot.v1",seed=old_proposed["seed"],k=k,
        source_old_proof=dict(old_proposed["proof_file"]),source_old_reference=dict(old_proposed["reference_input"]),
        scale=record(t),rho=record(RADIUS),old_radius=record(RADIUS),
        old_original_bias_hex=list(old["original_bias_hex"]),
        old_proposed_bias_hex=list(old["proposed_bias_hex"]),
        old_candidate_bias_sha256=old["candidate_bias_sha256"],
        new_original_bias_hex=[p[0].hex() for p in new],
        new_original_bias_sha256=original_digest,new_rounded_bias_hex=rounded,
        new_proposed_bias_hex=proposed,new_candidate_bias_sha256=digest,
        new_ideal_direction=[record(v) for v in z],new_gamma=record(gamma),sparse_support=support,
        actual_steps=list(old["actual_steps"])+[record(v) for v in steps],
        old_actual_signed_products=[record(v) for v in p],
        new_actual_signed_products=[record(v) for v in delta],
        actual_signed_products=[record(v) for v in full],
        actual_directional_products=[record(v) for v in (*full[:3],work.neg(full[3]))],
        required_signed_margins=[record(v) for v in margins],
        new_ideal_root_prediction=record(ideal_products[0]),
        new_rounding_error_products=[record(v) for v in error_products],
        new_rounding_error_inf=record(epsilon),new_rounding_bounds=[record(v) for v in bounds],
        new_inward_adjustments=adjustments,new_changed_words=sum(a[0].hex()!=b for a,b in zip(new,proposed)),
        algebraic_gates=gates,qualified=all(gates.values()),
        armijo_reference_threshold=record(work.div(full[0],work.checked(F(4)))),
        old_full_proof_and_slot_verification_required_externally=True,
        sparse_full_checker_provenance_required_externally=True,
        endpoint_evaluated=False,new_model_calls=0,new_AD_calls=0,new_LP_calls=0,
        expanded_weak_box_reference_Gamma_lower_bound=record(gamma),Gamma_optimal_value_computed=False,
        actual_qplus_gradient_claimed=False,finite_grid_success_guaranteed=False)


def run(document,sparse_saved,sparse_checked,mapping,old_proposed,new_bias,role,observation,saved=None):
    if type(observation) is not dict or observation:
        raise ValueError("fresh_E96_word_observation")
    work=Work("form_E96_mixed_words" if saved is None else "verify_E96_mixed_words")
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    try:
        work.need(__debug__,"no_optimized_E96_word_execution")
        values=prepare(document,sparse_saved,sparse_checked,mapping,old_proposed,new_bias,role,work)
        rows,z,gamma,old,k,t,radius,p,margins,new,digest,support=values
        rounded,proposed,adjustments=build_words(new,z,radius,work,saved)
        answer=metrics(rows,z,gamma,old_proposed,old,k,t,radius,p,margins,new,digest,support,
                       rounded,proposed,adjustments,work)
        if saved is not None:
            work.need(identical(answer,saved),"complete_saved_mixed_slot_exact_types")
        work.time_check()
        observation.update(complete=True,status="formed" if saved is None else "verified",
                           qualified=answer["qualified"])
        return answer
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
                           failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        observation.update(arithmetic=work.report(),word_calls=dict(work.word_calls),
                           partial_new_words={k:list(v) for k,v in work.partial_words.items()},wall_ns=time.perf_counter_ns()-wall,
                           cpu_ns=time.process_time_ns()-cpu,
                           scope="Registered Book primitives/checks and legacy checked returns; "
                                 "not every Python, GCD/LCM, unary-negation or serialization operation.")


def form(document,sparse_saved,sparse_checked,mapping,old_proposed,new_bias,role,observation):
    return run(document,sparse_saved,sparse_checked,mapping,old_proposed,new_bias,role,observation)


def verify(document,sparse_saved,sparse_checked,mapping,old_proposed,new_bias,role,saved,observation):
    answer=run(document,sparse_saved,sparse_checked,mapping,old_proposed,new_bias,role,observation,saved)
    return answer["qualified"]
