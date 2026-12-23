"""Independent stdlib word/schema checks for the new Stateful actual profile."""
from fractions import Fraction as F
import hashlib
import json
import math
import struct

ACTUAL_MANIFEST = "6ff0e711709c3c384a416237fa0b55e093b72b26635897a502876ca03d4999f3"
ACTUAL_COMMIT = "cd166db8a1c78668a035a2f52241d38a07f0a806"
PROFILE = "stateful-f64-count16-actual-two-step-v1"
MODES = ("text","image","audio","video")
DIMS = (16448,3072,16000,12288)
ACTIVE = (("base.adapter_w",(4,4,768),"<f4"),("base.adapter_b",(4,4),"<f4"),
          ("base.policy_w",(5,22),"<f4"),("base.policy_b",(5,),"<f4"))
ACTIVE += tuple(("base.head%d_%s"%(m,k),(d,16) if k=="w" else (d,),"<f4")
                for m,d in enumerate(DIMS) for k in ("w","b"))
ACTIVE += (("phase.U_0",(4,1),"<f8"),("phase.bias_0",(4,),"<f8"),
           ("phase.U_1",(4,4),"<f8"),("phase.bias_1",(4,),"<f8"),
           ("projection.weight",(44,),"<f8"),("projection.bias",(),"<f8"))


def need(ok,why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                       allow_nan=False)+"\n").encode("ascii")


def parse(raw):
    need(type(raw) is bytes,"Original JSON bytes required")
    def unique(items):
        result={}
        for key,value in items:
            need(key not in result,"Duplicate JSON key")
            result[key]=value
        return result
    def nonfinite(_):
        raise ValueError("Nonfinite JSON number")
    def number(token):
        value=float(token)
        need(math.isfinite(value),"Overflowing JSON numeric token")
        return value
    return json.loads(raw,object_pairs_hook=unique,parse_constant=nonfinite,parse_float=number)


def fields(value,names,why):
    need(type(value) is dict and set(value)==set(names),why)


def same(value,expected,why):
    need(type(value) is type(expected),why+" type")
    if type(expected) is dict:
        need(set(value)==set(expected),why+" keys")
        for k in expected:
            same(value[k],expected[k],why+"."+k)
    elif type(expected) in (list,tuple):
        need(len(value)==len(expected),why+" length")
        for a,b in zip(value,expected):
            same(a,b,why+" item")
    else:
        need(value==expected,why)
    return value


def digest(value):
    need(type(value) is str and len(value)==64 and all(c in "0123456789abcdef" for c in value),
         "Canonical SHA256")
    return value


def integer(value,lower,upper,why):
    need(type(value) is int and lower<=value<=upper,why)
    return value


def rational(value):
    need(type(value) is list and len(value)==2 and all(type(x) is str and len(x)<=512 for x in value),
         "Rational string pair")
    n,d=map(int,value)
    need(d>0 and value==[str(n),str(d)],"Canonical numerator/denominator")
    q=F(n,d)
    need([str(q.numerator),str(q.denominator)]==value,"Reduced Fraction")
    return q


def pair(q):
    q=F(q)
    return [str(q.numerator),str(q.denominator)]


def words_hex(text,kind,count):
    need(type(text) is str and kind in ("f","d") and type(count) is int and count>=0,
         "Typed word request")
    raw=bytes.fromhex(text)
    need(raw.hex()==text and len(raw)==count*(4 if kind=="f" else 8),"Canonical full words")
    values=struct.unpack("<%d%s"%(count,kind),raw)
    need(all(math.isfinite(v) for v in values),"Finite floating words")
    return raw,values


def unpack(raw,dtype,shape):
    need(type(raw) is bytes and dtype in ("<f4","<f8") and type(shape) is tuple,
         "Typed complete parameter bytes")
    count=math.prod(shape)
    need(len(raw)==count*(4 if dtype=="<f4" else 8),"Complete parameter extent")
    values=struct.unpack("<%d%s"%(count,"f" if dtype=="<f4" else "d"),raw)
    need(all(math.isfinite(x) for x in values),"Finite complete parameter words")
    return values


def represented_readout(physical):
    _,x=words_hex(physical.hex(),"d",16)
    double=tuple((v-(-.2))/.1 for v in x)
    need(all(math.isfinite(v) for v in double),"Finite represented F64 readout")
    try:
        single=struct.pack("<16f",*double)
    except OverflowError as exc:
        raise ValueError("F32 readout overflow") from exc
    need(all(math.isfinite(v) for v in struct.unpack("<16f",single)),"Finite F32 readout")
    return double,single


def integer_policy(raw):
    need(type(raw) is bytes and len(raw)==20,"Five complete original F32 probabilities")
    values=struct.unpack("<5f",raw)
    need(all(math.isfinite(v) and 0<v<1 for v in values),"Positive finite probability words")
    exact=tuple(F.from_float(v) for v in values)
    total=sum(exact,F(0));normalized=tuple(v/total for v in exact)
    quotas=tuple(11*v for v in normalized)
    floor=[q.numerator//q.denominator for q in quotas]
    remainder=tuple(q-n for q,n in zip(quotas,floor));left=11-sum(floor)
    need(0<=left<5,"Largest-remainder residue count")
    ranked=sorted(range(5),key=lambda i:(-remainder[i],i))
    counts=tuple(1+floor[i]+int(i in ranked[:left]) for i in range(5))
    need(min(counts)>=1 and sum(counts)==16,"Complete count16 simplex")
    return normalized,counts,tuple(floor),remainder,left

def model_identity(record,parameters,physical_signature):
    fields(record,("source_profile_sha256","physical_profile","physical_signature","sha256","parameters"),
           "Exact model identity schema")
    need(record["source_profile_sha256"]==ACTUAL_MANIFEST
         and record["physical_profile"]=="hepta.phase.carry.input1.scalar-reference.v1"
         and type(physical_signature) is str and record["physical_signature"]==physical_signature,
         "Frozen source and physical configuration")
    rows=record["parameters"]
    need(type(rows) is list and len(rows)==18 and type(parameters) is dict
         and set(parameters)=={name for name,_,_ in ACTIVE},"All18 active parameter blocks")
    description=[]
    decoded={}
    for row,(name,shape,dtype) in zip(rows,ACTIVE):
        fields(row,("name","dtype","shape","bytes","sha256","requires_grad"),
               "Exact parameter identity schema")
        need(row["name"]==name and row["dtype"]==dtype and row["shape"]==list(shape)
             and type(row["bytes"]) is int and type(row["requires_grad"]) is bool,
             "Parameter order, layout and metadata")
        same(row["shape"],list(shape),"Parameter shape types")
        raw=parameters[name];values=unpack(raw,dtype,shape)
        need(row["bytes"]==len(raw) and digest(row["sha256"])==sha(raw),"Full original parameter words")
        bound=1 if name in ("phase.U_0","phase.U_1","projection.weight") else 4
        need(all(abs(v)<=bound for v in values),"Declared parameter box")
        if not name.startswith("base."):
            decoded[name]=values
        description.append({"name":name,"dtype":dtype,"shape":list(shape),"bytes":len(raw),
                            "sha256":sha(raw),"requires_grad":row["requires_grad"]})
    desc={"profile":PROFILE,"source":ACTUAL_MANIFEST,
          "physical_profile":record["physical_profile"],"physical_signature":physical_signature,
          "parameters":description}
    need(digest(record["sha256"])==sha(canonical(desc)),"Independent whole model-seal reconstruction")
    return decoded


def expected_public_key(model_sha,root_physical,mask,initial_payloads,current_physical,
                        remaining,stopped,cache_payloads,observed_payloads):
    digest(model_sha)
    pieces=[PROFILE.encode(),model_sha.encode(),root_physical,mask]
    for mode,raw in initial_payloads:
        pieces.extend((bytes((mode,)),raw))
    for action,raw in observed_payloads:
        pieces.extend((bytes((action,)),raw))
    pieces.extend((current_physical,bytes((remaining,int(stopped)))))
    for mode,raw in cache_payloads:
        pieces.extend((bytes((mode,)),raw))
    raw=b"".join(len(part).to_bytes(8,"big")+part for part in pieces)
    return sha(raw)


def held_consistency(features,weight,bias,actual):
    need(len(features)==len(weight)==44 and math.isfinite(bias) and math.isfinite(actual),
         "Complete held-input operands")
    exact=sum((F.from_float(x)*F.from_float(w) for x,w in zip(features,weight)),
              F.from_float(bias))
    absolute=sum((abs(F.from_float(x)*F.from_float(w)) for x,w in zip(features,weight)),
                 abs(F.from_float(bias)))
    reference=math.tanh(float(exact))
    allowance=512*(2.0**-52)*max(1.0,float(absolute))
    error=abs(actual-reference)
    need(-1<=actual<=1 and error<=allowance,"Saved dot/tanh word-consistency allowance")
    return {"absolute_error":error,"allowed_absolute_error":allowance,
            "scope":"Independent exact-dot plus stdlib tanh consistency check; not a certified libm error bound or a physical integration replay."}


def ce_value(rewards,probabilities):
    need(len(rewards)==len(probabilities)>0 and all(type(r) is F for r in rewards)
         and all(type(p) is F and p>0 for p in probabilities)
         and sum(probabilities,F(0))==1,"Exact finite terminal law")
    represented=[float(r) for r in rewards]
    need(all(math.isfinite(x) for x in represented),"Finite once-rounded raw rewards")
    exponents=[-r for r in represented];center=max(exponents)
    terms=[float(p)*math.exp(u-center) for p,u in zip(probabilities,exponents)]
    total=math.fsum(terms)
    need(math.isfinite(total) and total>0,"Stable positive represented partition")
    value=-(center+math.log(total))
    need(math.isfinite(value),"Finite represented terminal CE")
    return {"value_f64":value,"value_f64_le_hex":struct.pack("<d",value).hex(),
            "eta":1,"reward_rounding":"Each exact unquantized Fraction reward is converted once to binary64.",
            "definition":"-log E[exp(-R)], stable centered logsumexp with math.fsum.",
            "Q32":False,"strict_outward_interval":False,"libm_certified":False}
