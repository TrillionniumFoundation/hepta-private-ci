"""Independent integer and CPU checks on pinned HIA images. No task or device execution."""
from copy import deepcopy
from hashlib import sha256
from itertools import permutations,product
from random import Random
import json
import sys
sys.dont_write_bytecode=True

from native import Native,HERE,PINS,BIAS,_read


def require(condition):
    if not condition:
        raise AssertionError("HIA check failed")


def interpret(doc,*args):
    """Minimal independent semantics only for these straight-line instructions."""
    fn,=doc["functions"]
    block,=fn["blocks"]
    require(fn["params"]==block["params"] and block["id"]==fn["entry"])
    env={v["name"]:x for v,x in zip(fn["params"],args,strict=True)}
    for instr in block["ops"]:
        xs=[env[k] for k in instr["args"]]
        out,=instr["out"]
        require(out["name"] not in env)
        match instr["op"]:
            case "const":
                value=instr["attrs"]["value"]
            case "int.sub.checked":
                value=xs[0]-xs[1]
                if value<0:
                    return None
            case "compare.gt":
                value=xs[0]>xs[1]
            case "select":
                value=xs[1] if xs[0] else xs[2]
            case _:
                raise ValueError("unsupported instruction")
        require((type(value) is int and 0<=value<2**64 and out["type"]=="u64") or
                (type(value) is bool and out["type"]=="bool"))
        env[out["name"]]=value
    result,=block["term"]["values"]
    require(block["term"]["op"]=="ret")
    return env[result]


def fixtures(native):
    summary={}
    for name in PINS:
        doc=json.loads((HERE/(name+".core.json")).read_bytes())
        payload=(HERE/(name+".workload.json")).read_bytes()
        cases=json.loads(payload)["cases"]
        returned=traps=0
        for case in cases:
            args=case["arguments"]
            expected=case["expected"]
            require(case["function"]==name==doc["functions"][0]["name"])
            value=interpret(doc,*args)
            if value is None:
                require(expected=={"status":"trapped"})
                traps+=1
                continue
            require(expected=={"status":"returned","values":[value]})
            if name=="pair_join16":
                ref=max(args)
                actual=native.join(*args)
            else:
                x,y,r=args
                ref=int(min(x,y)>2**31 and r==0)
                actual=int(native.accept(x-BIAS,y-BIAS,r))
            require(ref==actual==value)
            returned+=1
        summary[name]=dict(workload_sha256=sha256(payload).hexdigest(),
                           returned_correct=returned,core_traps_not_run_in_process=traps)
    return summary


def weights(native):
    for x,y in product(range(17),repeat=2):
        require(native.join(x,y)==max(x,y)==native.join(y,x))
    for x in range(17):
        require(native.join(x,x)==x)
    for x,y,z in product(range(17),repeat=3):
        left=native.join(native.join(x,y),z)
        right=native.join(x,native.join(y,z))
        require(left==right==max(x,y,z))
    return dict(exhaustive_pairs=17**2,exhaustive_triples=17**3,idempotent=17)


def gate(native):
    def compare(a,b,c):
        answer=native.accept(a,b,c)
        expected=min(a,b)>=1 and c==0
        require(type(answer) is bool and answer==expected)
    boundaries=(-BIAS,-BIAS+1,-1,0,1,BIAS-2,BIAS-1)
    failures=(0,1,2,2**31,2**32-1)
    for x,y,z in product(boundaries,boundaries,failures):
        compare(x,y,z)
    rng=Random(0x4c494e45)
    for i in range(12000):
        compare(rng.randrange(-BIAS,BIAS),rng.randrange(-BIAS,BIAS),
                rng.randrange(1,2**32) if i%2 else 0)
    return dict(boundary_tuples=len(boundaries)**2*len(failures),random_tuples=12000)


def rejection(native):
    count=0
    def denied(fn,*args):
        nonlocal count
        before=native.calls.copy()
        try:
            fn(*args)
        except ValueError:
            count+=1
        else:
            raise AssertionError("invalid input accepted")
        require(before==native.calls)
    for z in (-1,17,2**64,None,True,1.,'4'):
        denied(native.join,0,z)
        denied(native.join,z,0)
    for v in (-BIAS-1,BIAS,2**64,1.,False,None):
        denied(native.accept,v,1,0)
        denied(native.accept,1,v,0)
    for v in (-1,2**32,2**64,1.,False,None):
        denied(native.accept,1,1,v)
    denied(native.field,{"lex":{"zh":{}}},{"a":{}},["a","a"])
    denied(native.field,{"lex":{"zh":{}}},{"a":{}},["b"])
    denied(native.field,{"lex":{"zh":{}}},{"a":{"q":[1]*6}},["a"])
    return count


def merge(native):
    initial={"lex":{"zh":{"k":[12,0,0,0,0,0,0]},"en":{"m":[1]*7}}}
    parent=deepcopy(initial)
    edits={"a":{"k":[4,16,0,1,0,0,0]},"b":{"k":[0,0,9,0,0,0,7]},
           "c":{"new":[16]*7,"k":[0,0,0,0,0,0,12]}}
    target=deepcopy(initial)
    target["lex"]["zh"]={"k":[12,16,9,1,0,0,12],"new":[16]*7}
    for names in permutations(edits):
        child=native.field(initial,edits,names)
        require(child==target)
        child["lex"]["en"]["m"][0]=7
        require(initial==parent)
    # Recovery uses saved parent, since a max write has no subtraction inverse.
    require(native.field(initial,edits,[])==parent)
    return dict(orders=6,parent_unchanged=True,empty_replay=True)


def receipt(fixtures):
    # Local consistency only. This does not rerun the service-side checker.
    r=json.loads((HERE/"HIA_RECEIPT.json").read_bytes())
    for key in ("objective","cost_policy"):
        require(sha256((HERE/(key.upper()+".json")).read_bytes()).hexdigest()==r[key+"_sha256"])
    for name,pins in PINS.items():
        row=r[name]
        require(tuple(row[k+"_sha256"] for k in ("source","canonical_core","elf"))==pins)
        require(len(_read(name))==row["elf_bytes"])
        require(row["workload_sha256"]==fixtures[name]["workload_sha256"])
        require(row["native_returns"]==fixtures[name]["returned_correct"])
        require(row["native_traps"]==fixtures[name]["core_traps_not_run_in_process"])
        require(row["native_returns"]+row["native_traps"]==row["exact_fixture_matches"])
        require(row["backend"]=="hia-direct" and row["outcome"]=="unchanged")
        require(row["identical_baseline_and_candidate"] and not row["adopted"])
        require(row["claims"]=={k:"proved" for k in ("core_admission","behavior_equivalence",
                                                    "encoding_check","lowering_refinement")})
        require([q["result"] for q in row["proof_checks"]]==["sat"]+["unsat"]*4)
    return True


def run():
    native=Native(tempdir=HERE)
    proofs=fixtures(native)
    pair=weights(native)
    votes=gate(native)
    host=rejection(native)
    rows=merge(native)
    result=dict(fixtures=proofs,receipt_consistency=receipt(proofs),
                weights=pair,decisions=votes,rejected_before_ffi=host,
                copy_checks=rows,calls=native.calls,adopted=False)
    result["source_hashes"]={k:sha256((HERE/k).read_bytes()).hexdigest()
                             for k in ("native.py","check.py","HIA_RECEIPT.json")}
    return result


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
