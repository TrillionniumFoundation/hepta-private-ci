"""Synthetic exact proofs and wrappers only; no saved training file is opened."""
from fractions import Fraction as F
import copy
import hashlib
import json
from margin_certificate import ProofArithmetic,certificate,record
from strict_slots import form,verify
from strict_contract import OLD_DIRECTION_PUBLICATION
from backtrack_math import admit,candidate

def vec(value=0):
    return (F(value),)+(F(0),)*63

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def identity(value):
    raw=encoded(value)
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def inputs(seed=7103,positive=True):
    gradients=[vec(1),vec(1 if positive else -1),vec(1)]
    cost=vec(-1);signed=tuple(gradients)+(vec(1),)
    proof=certificate(signed,vec(1 if positive else 0),F(1 if positive else 0),
                      (F(1),F(0),F(0),F(0)) if positive else (F(1,2),F(1,2),F(0),F(0)),
                      ProofArithmetic())
    raw_g=[[record(v) for v in row] for row in gradients]
    raw_c=[record(v) for v in cost];bias=["0x0.0p+0"]*64
    old=dict(schema="hepta.hard-mac.direction-certificate.v1",seed=seed,
             gradients=raw_g,cost_gradient=raw_c,original_bias_hex=bias,
             cost_source=dict(bytes=1,sha256="1"*64),cost_publication="1"*40,LP={})
    old_pin=identity(old)
    reference=dict(path="/synthetic/CERTIFICATE_"+str(seed)+".json",**old_pin,cost_source=old["cost_source"])
    lp=dict(schema="hepta.hard-mac.strict-reference-margin.v1",complete=True,
            status=proof["status"],certificate=proof,model_calls=0,reverse_api_calls=0)
    saved=dict(schema="hepta.strict-margin.direction-certificate.v1",seed=seed,
        original_reference=reference,source_publication=OLD_DIRECTION_PUBLICATION,
        gradients=raw_g,cost_gradient=raw_c,original_bias_hex=bias,LP=lp)
    return saved,old,old_pin,identity(saved)

def admitted(seed=7103,positive=True):
    args=inputs(seed,positive);observation={}
    result=admit(*args,observation)
    return result,observation

def proposal(seed=7103,k=0,positive=True):
    data,_=admitted(seed,positive)
    common=dict(schema="hepta.strict-margin.stored-slot.v1",seed=seed,k=k,
        reference_input=data["reference_input"],proof_file=data["proof_pin"],
        endpoint_evaluated=False,new_gradient_calls=0)
    if positive:
        producer,independent={},{}
        value=form(data["original_bias_hex"],data["proof"],data["gradients"],k,producer)
        qualified=verify(data["original_bias_hex"],data["proof"],data["gradients"],k,value,independent)
        saved=common|dict(status="formed",producer=producer,independent=independent,
                          slot=value,qualified=qualified)
    else:
        saved=common|dict(status="not_formed_no_positive_reference_margin",qualified=False,
            reason=data["status"],quantized_global_impossibility_claimed=False)
    return candidate(data,k,saved,{})

def verify_fixture(saved):
    data,_=admitted(saved["seed"],saved.get("status")=="formed")
    return candidate(data,saved["k"],saved,{})

def changed(path,value):
    saved=proposal();cursor=saved
    for key in path[:-1]:cursor=cursor[key]
    cursor[path[-1]]=value
    return verify_fixture(saved)

def missing_slot():
    saved=proposal();del saved["slot"]
    return verify_fixture(saved)

def extra_wrapper():
    saved=proposal();saved["unexpected"]=False
    return verify_fixture(saved)

def bad_reference():
    args=list(inputs());args[1]=copy.deepcopy(args[1])
    args[1]["gradients"][0][0]=record(F(2))
    return admit(*args,{})

def bad_kappa():
    args=list(inputs());args[0]=copy.deepcopy(args[0])
    args[0]["LP"]["certificate"]["kappa"]=record(F(0))
    return admit(*args,{})

def overcap():
    args=list(inputs());args[0]=copy.deepcopy(args[0]);args[1]=copy.deepcopy(args[1])
    value=dict(numerator_hex=hex(1<<16384),denominator_hex="0x1")
    args[0]["gradients"][0][0]=value;args[1]["gradients"][0][0]=value
    return admit(*args,{})
