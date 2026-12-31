"""Deterministic original-domain inputs; Rust is the result oracle."""
import copy
from control_ndu_binding_protocol import MASK,frame,binding_record

def base():
    return dict(evaluated=["b","abstain","a"],rejected=["c"],pareto=["b","a"],advisory="a",disposition=3)

def values():
    rows=[]
    def add(name,value):rows.append((name,copy.deepcopy(value)))
    add("valid-scalarized",base())
    for tag in range(5):
        for advisory in (None,"a","abstain","foreign"):
            for pareto in ([],["a"],["abstain"],["b","a"]):
                value=base();value.update(disposition=tag,advisory=advisory,pareto=pareto)
                add(f"disposition-{tag}-{advisory}-{len(pareto)}-{pareto}",value)
    for mask in range(1,16):
        value=base()
        for bit,name in enumerate(("objective","policy","evaluation","uncertainty")):
            if mask&(1<<bit):value[name]=0
        value["rejected"]=["duplicate"]*129
        add(f"first-digest-mask-{mask}",value)
    for group in ("evaluated","rejected","pareto"):
        for count in (0,1,127,128,129):
            value=base();value[group]=[f"{group}-{i:03}" for i in range(count)]
            add(f"original-count-{group}-{count}",value)
    for group in ("evaluated","rejected","pareto"):
        value=base();value[group]=["z","z","a","a"]
        add("duplicate-first-"+group,value)
    value=base();value.update(evaluated=["z","z","a","a"],rejected=["b","b"],pareto=["c","c"])
    add("all-duplicates-first-evaluated",value)
    for rejected,pareto in ((["a"],["foreign"]),(["a"],["a"]),(["z"],["foreign"])):
        value=base();value.update(rejected=rejected,pareto=pareto)
        add(f"candidate-set-{rejected}-{pareto}",value)
    for split in (0,1,64,127,128):
        ids=[f"k{i:03}" for i in range(128)]
        value=base();value.update(evaluated=list(reversed(ids[:split])),rejected=list(reversed(ids[split:])),
                                 pareto=list(reversed(ids[:split])),advisory=None,disposition=2)
        add(f"complete-projection-partition-{split}",value)
    value=base();value.update(evaluated=[],rejected=[],pareto=[],advisory=None)
    add("all-empty-original-disposition-error",value)
    value=base();ids=[f"{i:03}"+("A._-:0z"*18)+"x" for i in range(128)]
    assert all(len(text)==130 for text in ids)
    ids=[text[:128] for text in ids]
    value.update(evaluated=list(reversed(ids)),rejected=[],pareto=ids,advisory=ids[-1],generation=MASK)
    add("maximum-projection-full-ID",value)
    value=base();value.update(evaluated=["a","A","0",".","_",":","-"],rejected=["z"],pareto=["a","A"],advisory="A")
    add("original-ASCII-order",value)
    for generation in (1,1<<32,1<<63,MASK):
        value=base();value["generation"]=generation;add(f"generation-{generation}",value)
    for name in ("objective","policy","evaluation","uncertainty"):
        value=base();value[name]=bytes(range(32));add("all-digest-bytes-"+name,value)
    return rows

def raw_cases():
    rows=[(name,frame(value)) for name,value in values()]
    for group in range(3):
        for count in (129,1<<32,1<<63,MASK):
            value=base();counts=[len(value[name]) for name in ("evaluated","rejected","pareto")];counts[group]=count
            rows.append((f"full-usize-count-{group}-{count}",frame(value,counts)))
            value["objective"]=0;rows.append((f"full-usize-earlier-digest-{group}-{count}",frame(value,counts)))
    value=base()
    rows.append(("full-usize-saturating-both",frame(value,(MASK,MASK,2))))
    return rows

def bindings():
    return [(name,binding_record(value)) for name,value in values()]
