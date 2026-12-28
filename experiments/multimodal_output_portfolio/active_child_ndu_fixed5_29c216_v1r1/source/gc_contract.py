"""New H1/N2 graph: active raw-flow children feed the actual native C0."""
from fractions import Fraction
import hashlib
import math
import re
import numpy as np
from natural400_common import checked, owned, seal
from h2_calls import keep, call

PROFILE = "ndu.actual-active-child.same-N2-C0.v1r1"
KEY = "ndu-active-child-ndu-fixed5-29c21622-v1r1"
ACTIVE_SOURCE = "1cd5681657514fc0d67df21c22f0595d3ea75ec1bb2a8ee4eb156db385388628"
JOINT_SOURCE = "a293a7dc5233ed8d21eb196d7de9b07366ed5496bf2db4ea1b9c602701f055e4"
COLUMNS = ("J", "H_T", "H_I", "H_A", "H_V")
STATE_NAMES = ("boundary", "active", "age", "escape")
STATE_SHAPES = ((1,8), (1,8,40), (1,8,8), (1,8))
SHAPES = ((64,257), (3072,), (16000,), (12288,))
KEYS = (("stop",),) + tuple(("paid", m, s) for m in range(4) for s in (-1,1))
GAINS = (1/8, 3/16, 1/4, 7/16)
DURATION = 1.0
ETA = 4.0
PRICE = Fraction(1,2000)
CASH_CAP = Fraction(1,16)
STEP = 2.0**-14
DIRECTION_SCALE = 2.0**-6
FD_ATOL = 2.0**-18
FD_RTOL = 2.0**-8
CASES = ("center", "parameters_minus", "parameters_plus", "gain_minus", "gain_plus")
NEW_WORDS = 16255

def sha(x, label):
    if type(x) is not str or re.fullmatch(r"[0-9a-f]{64}", x) is None or x == "0"*64:
        raise ValueError(label+": exact nonzero SHA256")
    return x

def same(a, b, label):
    if type(a) is not np.ndarray or type(b) is not np.ndarray or a.shape != b.shape or a.dtype.str != b.dtype.str or a.tobytes() != b.tobytes():
        raise ValueError(label+": exact original words required")

def arrays(values, shapes, label):
    if type(values) is not tuple or len(values) != len(shapes):
        raise TypeError(label+": complete tuple")
    result=[]
    for v,s in zip(values,shapes):
        checked(v,s,label)
        if np.max(np.abs(v),initial=0.0)>2.0**20:
            raise ValueError(label+": bounded seed")
        result.append(owned(v))
    return tuple(result)

def zeros_state():
    return {k:np.zeros(s,dtype="<f8") for k,s in zip(STATE_NAMES,STATE_SHAPES)}

def zeros_boundary():
    return {"output":tuple(np.zeros(s,dtype="<f8") for s in SHAPES),
            "raw":tuple(np.zeros(s,dtype="<f8") for s in SHAPES), "state":zeros_state()}

def boundary(v):
    if type(v) is not dict or set(v)!={"output","raw","state"}:
        raise TypeError("Distinct output/raw/full-state terminal boundary")
    if type(v["state"]) is not dict or set(v["state"])!=set(STATE_NAMES):
        raise TypeError("Four physical-state fields")
    return {"output":arrays(v["output"],SHAPES,"output seed"),
        "raw":arrays(v["raw"],SHAPES,"already raw seed"),
        "state":dict(zip(STATE_NAMES,arrays(tuple(v["state"][k] for k in STATE_NAMES),STATE_SHAPES,"state seed")))}

def scaled(v, weight):
    if type(weight) not in (float,int) or not math.isfinite(weight):
        raise ValueError("Finite scalar adjoint")
    if v is None:return zeros_boundary()
    v=boundary(v)
    return {"output":tuple(owned(weight*a) for a in v["output"]),
        "raw":tuple(owned(weight*a) for a in v["raw"]),
        "state":{k:owned(weight*v["state"][k]) for k in STATE_NAMES}}

def add_state(dst, src):
    for k in STATE_NAMES:dst[k]+=src[k]

def failure(retain,label,exc,prefix):
    try:keep(retain,label,dict(prefix,error={"type":type(exc).__name__,"message":str(exc)}))
    except BaseException as secondary:exc.add_note("Failure capture unavailable: "+repr(secondary))

def sink(retain):
    if not callable(retain):raise TypeError("Root-admitted complete typed durable sink")
    return lambda label,value:keep(retain,label,value)

def node_identity(node):
    meta=(PROFILE,node["key"],node["base_identity"],node["owner_identity"],
          node["packet_identity"],node["parent_identity"],node["cache"].identity,
          node["physical_identity"],node["flow_identity"],node["path_budget"],
          node["time"],node["event_identity"])
    aa=tuple((k,getattr(node["state"],k)) for k in STATE_NAMES)
    aa+=tuple(("raw"+str(m),a) for m,a in enumerate(node["raws"]))
    aa+=tuple(("output"+str(m),a) for m,a in enumerate(node["outputs"]))
    return seal("active-child-node:"+repr(meta),aa)

def matrix():
    return {"complete_N2_forwards":5,"rows_per_forward":2,
        "actual_root_initializations":10,"common_original_actuator_calls":40,
        "actual_active_children":80,"active_candidate_calls":80,
        "actual_physical_ticks":1280,"actual_readout_head_pairs":90,
        "actual_actor_feature_calls":80,"actual_event_law_calls":80,
        "critic_forwards":10,"policy_forwards":10,"terminal_provider_calls":90,
        "CE_cells":235,"raw_CE_calls":470,"event_log_rows":40,
        "native_LINEARIZE":40,"native_VJP":8,
        "center_active_contexts":16,"columns_per_context":5,
        "active_candidate_raw_pullbacks":80,"active_readout_pullbacks":80,
        "common_candidate_raw_pullbacks":40,"root_readout_pullbacks":10,
        "physical_trace_pullbacks":80,"initial_pullbacks":10,"input_pullbacks":10,
        "critic_pullbacks":10,"event_law_pullbacks":40,
        "fixed_FD_comparisons":10,"new_targets":0,"encoder_forwards":0,
        "hard_codec_calls":0,"optimizer_steps":0}

def value_identity(label,value):
    """Bind plain retained scalar/container/array words, never live capabilities."""
    aa=[];active=set()
    def visit(v):
        if type(v) is np.ndarray:
            name="a"+str(len(aa));aa.append((name,v));return ("array",name)
        if type(v) is float:
            if not math.isfinite(v):raise ValueError("Finite semantic seal")
            return ("f64",v.hex())
        if type(v) is Fraction:return ("fraction",v.numerator,v.denominator)
        if v is None or type(v) in (str,int,bool,bytes):return (type(v).__name__,v)
        if type(v) not in (tuple,list,dict):raise TypeError("No object or capability in scalar graph seal")
        if id(v) in active:raise ValueError("No cyclic scalar graph")
        active.add(id(v))
        try:
            if type(v) is dict:return ("dict",tuple((visit(k),visit(x)) for k,x in v.items()))
            return (type(v).__name__,tuple(visit(x) for x in v))
        finally:active.remove(id(v))
    meta=visit(value)
    return seal(PROFILE+":"+label+":"+repr(meta),tuple(aa))

