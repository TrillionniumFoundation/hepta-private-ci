"""Run unchanged frozen data/caller functions with explicit numeric backends."""
import ast
from collections import Counter
import csv
from fractions import Fraction
import hashlib
import importlib
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "frozen_sources"
MAX_U64 = (1 << 64) - 1
ARGUMENTS = {"perceive":4,"remember":4,"predict":3,"control":4,"local_credit":5,"verify":4,"read_gate":4}
def encode(obj):
    return (json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
def digest(data):
    return hashlib.sha256(data).hexdigest()
def check(condition,reason):
    if not condition:
        raise ValueError(reason)
def verify_frozen():
    for row in json.loads((ROOT/"FETCHED_SOURCES.json").read_text()):
        data=(ROOT/row["relative_path"]).read_bytes()
        blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        check(digest(data)==row["sha256"] and blob==row["git_blob"],"frozen source "+row["name"])
def frozen_modules():
    verify_frozen()
    if str(SOURCE) not in sys.path:
        sys.path.insert(0,str(SOURCE))
    roles=importlib.import_module("seven_roles")
    delivery=importlib.import_module("seven_delivery")
    constants=ast.parse((SOURCE/"labels.py").read_text())
    assignment=next(node for node in constants.body if isinstance(node,ast.Assign)
                    and any(isinstance(t,ast.Name) and t.id=="FILES" for t in node.targets))
    files=ast.literal_eval(assignment.value)
    parsed=ast.parse((SOURCE/"seven_inputs.py").read_text())
    function=next(node for node in parsed.body if isinstance(node,ast.FunctionDef) and node.name=="make")
    namespace={"csv":csv,"F":Fraction,"sha256":hashlib.sha256,"check":check,"FILES":files}
    exec(compile(ast.Module(body=[function],type_ignores=[]),str(SOURCE/"seven_inputs.py"),"exec"),namespace)
    return roles,delivery,namespace["make"]
def perceive(votes,agrees,radius,median):
    if not (1<=votes<=7 and agrees<=1 and radius<=4161600 and median<=4161600):
        return MAX_U64
    return 4*votes+2*agrees+int(radius>median)
def unpack(packed):
    return tuple((packed>>offset)&65535 for offset in (0,16,32,48))
def remember(packed,cheap,paid,truth):
    n,w,loss,disagreement=unpack(packed)
    if not (n<4096 and w+loss<=disagreement<=n and max(cheap,paid,truth)<64):
        return MAX_U64
    return packed+1+(int(cheap!=paid)<<48)+(int(paid==truth!=cheap)<<16)+(int(cheap==truth!=paid)<<32)
def predict(score,packed,buy):
    n,w,loss,disagreement=unpack(packed)
    if not (n<=4096 and w+loss<=disagreement<=n and score<=262144 and buy<=1):
        return MAX_U64
    value=score+buy*(16*(w-loss)-n)
    return value if 0<=value<=262144 else MAX_U64
def control(incumbent,best,threshold,score):
    if not (max(incumbent,threshold)<=7 and max(best,score)<=262144):
        return MAX_U64
    return threshold if score>best or (score==best and threshold<incumbent) else incumbent
def local_credit(n,w,loss,old,k):
    if not (n<=4096 and w+loss<=n and old<=1 and k<=4096):
        return MAX_U64
    favorable,adverse=(w,loss) if old==0 else (loss,w)
    erase=min(k,favorable)
    additional=min(k-erase,n-w-loss)
    credit=16*(favorable-erase)+(n if old else 0)
    cost=16*(adverse+erase+additional)+(0 if old else n)
    return 1-old if credit>cost else old
def verify(parent,baseline,proposal,candidate):
    if not (max(parent,proposal)<1<<32 and max(baseline,candidate)<=262144):
        return MAX_U64
    return proposal if candidate>baseline else parent
def read_gate(policy,group,width,remaining):
    if not (policy<1<<32 and 4<=group<32 and 0<width<=64 and remaining<=131072):
        return MAX_U64
    wanted=((policy>>group)&1)*width
    return wanted if wanted<=remaining else MAX_U64
REFERENCE_OPS={name:globals()[name] for name in ARGUMENTS}
def reference_ops(trace=None):
    def wrapped(name):
        def run(*args):
            check(len(args)==ARGUMENTS[name] and all(type(v) is int and 0<=v<=MAX_U64 for v in args),"unsigned scalar reference input")
            result=REFERENCE_OPS[name](*args)
            if trace is not None:
                trace.append({"function":name,"arguments":list(args),"result":result})
            return result
        return run
    return {name:wrapped(name) for name in ARGUMENTS}
def describe_environment():
    import os,platform
    return {"python":sys.version,"implementation":platform.python_implementation(),
            "platform":platform.platform(),"machine":platform.machine(),"logical_cpus_visible":os.cpu_count(),
            "affinity_cpus":len(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
            "timing_unit":"seconds","energy":"not measured","network":"not used during numerical experiments"}
