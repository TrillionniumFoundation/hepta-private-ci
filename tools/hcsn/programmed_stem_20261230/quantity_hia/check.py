"""Offline evidence using synthetic graphs, a separate exact rule engine, and prior arithmetic fixtures."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
from random import Random
from copy import deepcopy
import ctypes as C
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from quantity_cell import QuantityCell,OPS,LIMIT
from unit_hia import sha
from audit_unit import rule,axes,verify,Z

A=(1,0,0,0,0,0)
B=(0,1,0,0,0,0)
T=(0,0,1,0,0,0)
M=(8,0,0,0,0,0)
MAX="9"*64

def refnum(s):
    if "/" not in s:return Fraction(s)
    a,b=s.split("/")
    return Fraction(int(a),int(b))

def reference(values,events,output=None):
    """Independent straight-line implementation for well-formed SSA graphs, including math failure."""
    def fit(z):return len(str(abs(z.numerator)))<=64 and len(str(z.denominator))<=64
    table={k:(refnum(v),tuple(u)) for k,(v,u) in values.items()}
    last=None
    for dst,op,l,r in events:
        a,x=table[l]
        b,y=table[r]
        code,_,unit=rule(OPS.index(op),x,y)
        if code:return None,("ok","invalid","unit_mismatch","exponent_overflow")[code]
        if op=="div" and not b:return None,"zero"
        z={"add":lambda:a+b,"sub":lambda:a-b,"mul":lambda:a*b,"div":lambda:a/b}[op]()
        if not fit(z):return None,"capacity"
        table[dst]=(z,unit)
        last=dst
    number,unit=table[last if output is None else output]
    return (str(number),unit),"ok"

def examples():
    # Directed rate, nested ratio, shared subgraph, cancellation, bounds and alias counterexamples.
    return {
        "rate":({0:("12.50",A),1:("5",B)},[(2,"div",0,1)]),
        "cost":({0:("12.50",A),1:("5",B),2:("3",B)},[(3,"div",0,1),(4,"mul",3,2)]),
        "expiry":({0:("1/3",T),1:("2",T)},[(2,"sub",0,1)]),
        "rational":({0:("1",A),1:("3",B)},[(2,"div",0,1),(3,"mul",2,1)]),
        "nested":({0:("-7",A),1:("5",B),2:("3",T)},[(3,"div",0,1),(4,"div",1,2),(5,"mul",3,4),(6,"mul",5,2)]),
        "reuse":({0:("7",A),1:("5",B)},[(2,"div",0,1),(3,"mul",2,1),(4,"mul",2,1),(5,"add",3,4)]),
        "reuse_query":({0:("7",A),1:("5",B)},[(2,"div",0,1),(3,"mul",2,1),(4,"mul",2,1),(5,"add",3,4)],2),
        "alias":({0:("2",A)},[(1,"div",0,0)]),
        "zero_den":({0:("2",A)},[(1,"sub",0,0),(2,"div",0,1),(3,"add",2,2)],0),
        "zero_unit":({0:("0",T),1:("1",B)},[(2,"mul",0,1)]),
        "scale_hidden":({0:("1",A),1:("1",A)},[(2,"add",0,1)]),
        "hidden_alias":({0:("1",A),1:("1",B)},[(2,"add",0,1)]),
        "same_add":({0:("2",Z)},[(1,"add",0,0)]),
        "same_mul":({0:("2",Z)},[(1,"mul",0,0)]),
        "exp_fail":({0:("1",M),1:("2",A)},[(2,"mul",0,1),(3,"div",2,1)]),
        "exp_pass":({0:("1",M),1:("2",A)},[(2,"div",1,1),(3,"mul",0,2)]),
        "capacity_fail":({0:(MAX,Z),1:("1",Z)},[(2,"add",0,1),(3,"sub",2,1)]),
        "capacity_pass":({0:(MAX,Z),1:("1",Z)},[(2,"sub",1,1),(3,"add",0,2)]),
        "old_branch":({0:("1",A),1:("3",B)},[(2,"div",0,1)]+[(i+1,"add",i,i) for i in range(2,7)]),
        "max_chain":({0:("1/3",T),1:("-1",Z)},[(i+2,"mul",0 if i==0 else i+1,1) for i in range(LIMIT)]),
        "max_sources":({i:("6/-9",T) for i in range(LIMIT)},[],LIMIT-1),
        "max_id":({2**31-1:("-0.000",A)},[],2**31-1),
    }

def graphs():
    # A weighted mix of well-typed edges, freely chosen edges, and deliberate first-step errors.
    r=Random(280319)
    literals=("0","1","-1","-3.75","0.125","9/-4","-2/-3","5/6","7","13/7","-0.50")
    def unit():return tuple(r.randint(-2,2) for _ in range(6))
    for k in range(512):
        x,y=unit(),unit()
        units=[x,x,y,y,Z,Z]
        inputs={i:(r.choice(literals),u) for i,u in enumerate(units)}
        events=[]
        for step in range(1+k%8):
            n=len(units)
            op=r.choice(OPS)
            left=r.randrange(n)
            candidates=[j for j in range(n) if units[left]==units[j]]
            right=r.choice(candidates) if op in ("add","sub") and k%3 else r.randrange(n)
            events.append((n,op,left,right))
            _,_,u=rule(OPS.index(op),units[left],units[right])
            units.append(Z if u is None else u)
        yield inputs,events

def syntax(h):
    v={0:("2",A),1:("1",B)}
    good=[(2,"div",0,1)]
    samples=[
        ("invalid",None,[],None),("invalid",v,None,None),("unknown",v,[],None),
        ("invalid",v,[],True),("invalid",v,[],2**31),("unknown",v,[],8),
        ("invalid",v,[None],None),("invalid",v,[(2,"rdiv",0,1)],None),
        ("invalid",v,[(True,"add",0,1)],None),("invalid",v,[(2,"add",0,1.)],None),
        ("unknown",v,[(2,"add",0,3),(3,"mul",0,1)],None),
        ("conflict",v,[(1,"mul",0,1)],None),
        ("conflict",v,good+[(2,"sub",0,0)],2),
        ("invalid",{-1:("1",A)},[],0),("invalid",{True:("1",A)},[],0),
        ("invalid",{2**31:("1",A)},[],0),
        ("capacity",{i:("0",Z) for i in range(LIMIT+1)},[],0),
        ("capacity",v,good*(LIMIT+1),None),("unknown",v,good,99),
        ("unit_mismatch",v,good+[(3,"sub",0,1),(4,"mul",2,2)],2)
    ]
    for val in (None,[],{},1,"1","1.0",("2",None),("2",[]),("2",Z+(0,)),("2",(True,)*6),
                ("2",(9,)*6),("2",(-9,)*6),("2",(0.0,)*6)):
        samples.append(("invalid",{0:val},[],0))
    for val in (None,1,True,1.1,"01","1.",".5","-00","x","2/-03","9"*65,"1/","-"," 2","2e3"):
        samples.append(("invalid",{0:(val,Z)},[],0))
    samples.append(("zero",{0:("5/0",Z)},[],0))
    counts=Counter()
    for why,w,e,o in samples:
        assert h.run(w,e,o) is None and h.last_status==why,(why,h.last_status)
        counts[why]+=1
    assert len(h.trace)==0
    return counts

def guard(h):
    # Deliberately alter test-owned frames only. Confirm no arithmetic after the failed check.
    before=h.stats()
    for memory,at in ((h._units.src,24),(h._numbers._engine.src,396)):
        address=C.addressof(memory)+at
        original=C.string_at(address,1)
        try:
            C.memmove(address,bytes([original[0]^1]),1)
            assert h.apply("add",("4",A),("7",A)) is None and h.last_status=="model_changed"
        finally:C.memmove(address,original,1)
    assert before["gates"]==h.stats()["gates"] and before["number"]==h.stats()["number"]
    # Exact same persistent low-plane sign inversion as the bare native ablation.
    address=C.addressof(h._units.src)+24
    original=C.string_at(address,17*128*4)
    changed=b"".join(((2**32-int.from_bytes(original[i:i+4],"little"))%2**32).to_bytes(4,"little")
                     for i in range(0,len(original),4))
    stopped=0
    try:
        C.memmove(address,changed,len(changed))
        for op,x,y in axes(0):
            assert h.apply(OPS[op],("1",x),("1",y)) is None and h.last_status=="model_changed"
            stopped+=1
    finally:C.memmove(address,original,len(original))
    assert before["gates"]==h.stats()["gates"] and before["number"]==h.stats()["number"]
    # A test fixture injects a change after the gate has read the units and before the result is returned.
    call=h._units.gate
    byte=h._units.src[24]
    def altered(*args):
        answer=call(*args)
        h._units.src[24]=bytes((byte[0]^1,))
        return answer
    try:
        h._units.gate=altered
        assert h.apply("add",("4",A),("7",A)) is None and h.last_status=="model_changed"
    finally:
        del h._units.gate
        h._units.src[24]=byte
    assert h.apply("add",("4",A),("7",A))==("11",A)
    return {"before":2,"after":1,"low_plane_denied":stopped,"restored":True}

def exercise(h):
    old=(HERE.parent/"field_fraction/RESULTS.json").read_bytes()
    assert sha(old)=="7be1f8e30b3bbaaa5268b1690d6db55f6171a0194e3eb4af3c6b1474e5969703"
    fixtures={}
    for name,args in examples().items():
        copy=deepcopy(args)
        expected=reference(*args)
        result=(h.run(*args),h.last_status)
        assert result==expected and copy==args,(name,result,expected)
        fixtures[name]=result
    assert fixtures["old_branch"][0][0]=="32/3"
    assert all(a["ablation"]["original"][0]==fixtures["rational"][0][0] for a in json.loads(old))
    assert fixtures["same_add"]==fixtures["same_mul"] and fixtures["reuse"][0]==("14",A)
    assert h.run({1:["1.25",list(A)],2:["0.25",list(A)]},[[3,"sub",2,1]])==("-1",A)
    assert h.apply("div",("-1/2",B),("-1/8",B))==("4",Z)
    prior=h.stats()["issued"]
    assert h.apply("sub",("0",A),("0",B)) is None and h.last_status=="unit_mismatch"
    assert h.stats()["issued"]==prior
    shape=syntax(h)
    counts=Counter()
    records=[]
    depths=Counter()
    for values,events in graphs():
        ref=reference(values,events)
        actual=h.run(values,events),h.last_status
        assert actual==ref,(actual,ref)
        counts[h.last_status]+=1
        if actual[0] is not None:depths[len(events)]+=1
        records.append(actual)
    return dict(fixtures=fixtures,malformed=shape,comparison=counts,accepted_depths=depths,
                answers_sha=sha(json.dumps(records).encode()),integrity=guard(h),stats=h.stats())

def main():
    deps=Path(sys.argv[1]).resolve()
    args=[None]+sys.argv[2:]
    result={"schema":"quantity-hia-v1","machines":[]}
    for i,cp in enumerate(args):
        with QuantityCell(deps,cp) as h:
            if i==0:result["shared_unit"]=verify(h._units)
            part=exercise(h)
            if i==0:result["graphs"]=part
            else:assert result["graphs"]==part
            result["machines"].append(h.identity)
        try:h.run({},[])
        except RuntimeError:pass
        else:raise AssertionError("closed cell")
    print(json.dumps(result,sort_keys=True,indent=1))
if __name__=="__main__":main()
