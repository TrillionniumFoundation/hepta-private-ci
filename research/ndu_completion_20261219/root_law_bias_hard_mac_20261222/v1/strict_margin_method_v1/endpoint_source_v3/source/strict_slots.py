"""Fixed eight binary64 slots; exact reference margins, no model/endpoint calls."""
from fractions import Fraction as F
import hashlib
import math
import struct
import time
from margin_certificate import (ProofArithmetic, need, record, parse_record, rows,
                                dot, identical)

RADIUS=F(1,16)

def word(text, work):
    need(type(text) is str and len(text)<=80,"bounded_binary64_hex")
    value=float.fromhex(text)
    need(math.isfinite(value) and value.hex()==text,"canonical_finite_binary64")
    return value,work.checked(F.from_float(value))

def bits(value):
    return struct.unpack("<Q",struct.pack("<d",value))[0]

def inputs(bias,proof,references,k,work):
    need(type(k) is int and 0<=k<8 and type(bias) is list and len(bias)==64,"fixed_slot_input")
    need(type(references) in (list,tuple) and len(references)==4,"four_reference_rows")
    original=rows(*references,work=work)
    need(proof["kind"]=="exact_maxmin_primal_dual" and proof["status"]=="positive_reference_margin",
         "positive_independently_verified_proof_required")
    need(type(proof.get("direction")) is list and len(proof["direction"])==64
         and type(proof.get("row_l1_norms")) is list and len(proof["row_l1_norms"])==4,
         "bounded_proof_direction_and_norms")
    direction=tuple(parse_record(x,work) for x in proof["direction"])
    norms=tuple(parse_record(x,work) for x in proof["row_l1_norms"])
    kappa=parse_record(proof["kappa"],work)
    need(len(direction)==64 and len(norms)==4 and kappa>0 and all(n>0 for n in norms)
         and parse_record(proof["direction_radius"],work)==RADIUS
         and all(abs(x)<=RADIUS for x in direction),"bounded_positive_margin_direction")
    old=tuple(word(x,work) for x in bias)
    return original,direction,norms,kappa,old,work.checked(F(1,1<<k))

def nearest(target,value,work):
    """Check RN-even against adjacent binary64 numbers; no producer conversion is used."""
    actual=work.checked(F.from_float(value));distance=work.checked(abs(work.add(target,-actual)))
    even=bits(value)%2==0
    if target==0:
        need(bits(value)==0,"exact_rational_zero_rounds_positive_zero")
    elif value==0:
        need(bool(bits(value)>>63)==(target<0),"rounded_zero_sign")
    for sign in (-1,1):
        neighbor=math.nextafter(value,-math.inf if sign<0 else math.inf)
        if math.isfinite(neighbor):
            gap=work.checked(abs(work.add(target,-work.checked(F.from_float(neighbor)))))
            need(distance<gap or (distance==gap and even),"saved_RN_even_neighbor")
        elif (target>actual if sign>0 else target<actual):
            inward=math.nextafter(value,0.0)
            half=work.div(work.checked(abs(work.add(actual,-work.checked(F.from_float(inward))))),F(2))
            need(distance<half or (distance==half and even),"finite_overflow_rounding_boundary")

def metrics(bias,rounded,proposed,original,direction,norms,kappa,old,t,k,adjustments,work):
    steps=tuple(work.add(word(text,work)[1],-pair[1]) for text,pair in zip(proposed,old,strict=True))
    radius=work.mul(t,RADIUS)
    need(all(abs(s)<=radius for s in steps),"actual_scaled_radius")
    signed=tuple(dot(row,steps,work) for row in original)
    margins=tuple(work.div(work.mul(work.mul(work.mul(t,RADIUS),kappa),n),F(2)) for n in norms)
    gates={name:value>=margin for name,value,margin in zip(
        ("root_half_margin","quality_half_margin","negative_pixel_half_margin","negative_MAC_half_margin"),
        signed,margins,strict=True)}
    ideal=tuple(work.mul(t,d) for d in direction)
    error=tuple(work.add(s,-v) for s,v in zip(steps,ideal,strict=True))
    max_error=work.checked(max(abs(x) for x in error))
    error_bounds=tuple(work.mul(n,max_error) for n in norms)
    original_products=signed[:3]+(work.checked(-signed[3]),)
    raw=struct.pack("<64d",*[float.fromhex(x) for x in proposed])
    return dict(schema="hepta.strict-reference-margin.slot.v1",k=k,scale=record(t),
        original_bias_hex=list(bias),rounded_bias_hex=rounded,proposed_bias_hex=proposed,
        candidate_bias_sha256=hashlib.sha256(raw).hexdigest(),
        actual_steps=[record(s) for s in steps],actual_signed_products=[record(x) for x in signed],
        actual_directional_products=[record(x) for x in original_products],
        required_signed_margins=[record(x) for x in margins],algebraic_gates=gates,
        qualified=all(gates.values()),inward_adjustments=adjustments,
        changed_coordinates=sum(x!=0 for x in steps),
        changed_words=sum(a!=b for a,b in zip(bias,proposed,strict=True)),
        actual_step_error_inf=record(max_error),
        reference_rounding_error_bounds=[record(x) for x in error_bounds],
        armijo_reference_threshold=record(work.div(signed[0],F(4))),
        endpoint_evaluated=False,quantized_success_guaranteed=False,
        actual_qplus_gradient_claimed=False,new_gradient_calls=0,
        unknown_remainder_bounds_filled=False,
        scope="Four saved smooth reference margins only; actual five endpoint gates remain separate.")

def form(bias,proof,references,k,observation):
    need(type(observation) is dict and not observation,"fresh_slot_observation")
    work=ProofArithmetic();wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    try:
        original,direction,norms,kappa,old,t=inputs(bias,proof,references,k,work)
        rounded,proposed,adjustments=[],[],[]
        radius=work.mul(t,RADIUS)
        for j,(pair,d) in enumerate(zip(old,direction,strict=True)):
            target=work.add(pair[1],work.mul(t,d))
            value=float(target)
            need(math.isfinite(value),"finite_single_rounded_word")
            rounded.append(value.hex())
            step=work.add(work.checked(F.from_float(value)),-pair[1])
            if abs(step)>radius:
                value=math.nextafter(value,pair[0]);adjustments.append(j)
            proposed.append(value.hex())
        answer=metrics(bias,rounded,proposed,original,direction,norms,kappa,old,t,k,adjustments,work)
        observation.update(complete=True,status="formed",qualified=answer["qualified"])
        return answer
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
            failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        observation.update(fraction_checks=work.report(),wall_ns=time.perf_counter_ns()-wall,
                           cpu_ns=time.process_time_ns()-cpu)

def verify(bias,proof,references,k,saved,observation):
    need(type(observation) is dict and not observation,"fresh_slot_verifier_observation")
    work=ProofArithmetic();wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    try:
        original,direction,norms,kappa,old,t=inputs(bias,proof,references,k,work)
        need(type(saved) is dict and type(saved.get("rounded_bias_hex")) is list
             and type(saved.get("proposed_bias_hex")) is list
             and len(saved["rounded_bias_hex"])==len(saved["proposed_bias_hex"])==64,"complete_word_vectors")
        radius=work.mul(t,RADIUS);adjustments=[];expected=[]
        for j,(pair,d,text) in enumerate(zip(old,direction,saved["rounded_bias_hex"],strict=True)):
            value,exact=word(text,work)
            target=work.add(pair[1],work.mul(t,d))
            nearest(target,value,work)
            if abs(work.add(exact,-pair[1]))>radius:
                value=math.nextafter(value,pair[0]);adjustments.append(j)
            expected.append(value.hex())
        need(expected==saved["proposed_bias_hex"],"one_inward_step_from_RN_word")
        answer=metrics(bias,list(saved["rounded_bias_hex"]),expected,original,direction,norms,kappa,
                       old,t,k,adjustments,work)
        need(identical(answer,saved),"complete_exact_saved_slot")
        observation.update(complete=True,status="verified",qualified=answer["qualified"])
        return answer["qualified"]
    except BaseException as error:
        observation.update(complete=False,status="unresolved_incomplete",
            failure=dict(type=type(error).__name__,message=str(error)))
        raise
    finally:
        observation.update(fraction_checks=work.report(),wall_ns=time.perf_counter_ns()-wall,
                           cpu_ns=time.process_time_ns()-cpu)
