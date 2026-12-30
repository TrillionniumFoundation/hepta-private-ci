"""Independent standard-library reconstruction of physical-readback summaries. Does not run the network."""
from array import array
from copy import deepcopy
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import json,sys
if __package__:
    from . import hia_draft_cases as c
else:
    import hia_draft_cases as c

HERE=Path(__file__).resolve().parent
need=c.need
LAYOUT=dict(draft=[961,0,672],clinc=[1017,672,822],alarm=[1012,822,884],
            reserve=[66,884,902],turn=[48,902,940])


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def vector_hash(seq):
    items=array("q",seq)
    if sys.byteorder!="little":
        items.byteswap()
    return sha256(items).hexdigest()


def derive():
    # Independently translate each semantic class from the old draft state machine.
    outputs=[[],[]]
    tables=[[0]*(961*672) for _ in range(2)]
    for s,i,v in c.cases():
        old=(s-1)//2
        rel=0 if v==1440 else 1 if v==old else 2
        if i==0:
            k=rel-1
        elif i in (1,2):
            k=2+(i-1)*3+rel
        elif i==3:
            k=7+rel
        else:
            k=6+i
        pos=(s*16+k)*14
        baseline=c.rule(s,i,v)
        override=baseline[1]!=1440 and v==1440
        for j,answer in enumerate((baseline,(s-1,1440) if override else baseline)):
            nxt,proposal=answer
            outputs[j].append((nxt,None if proposal==1440 else proposal))
            indirect=(i==0 or i in (2,3) and s!=0 and rel==2)
            if indirect:
                need(nxt==2*v+1,"indirect")
            literal=0 if indirect else nxt
            code=literal|(int(indirect)<<12)|(int(proposal!=1440)<<13)
            tables[j][pos:pos+14]=[1 if (code>>b)&1 else -1 for b in range(14)]
    stream=c.history(list(c.mixed()))
    return dict(classes=len(outputs[0]),different=sum(x!=y for x,y in zip(*outputs)),
        original=c.fp(outputs[0]),sibling=c.fp(outputs[1]),stream=len(stream),sequence=c.fp(stream),
        proposals=sum(v!=1440 for _,v in stream)),list(map(vector_hash,tables))


def reference(base):
    turn=load(base/"turn_resolve_physical.json")
    clinc=load(base/"role_intent_readback.json")["patched"]
    alarm=load(base/"alarm_physical.json")
    draft,tables=derive()
    capacity=vector_hash(12 if (i&j).bit_count()%2==0 else -12 for i in range(1017) for j in range(1017))
    return dict(act=turn["act"],draft=draft,slots=tables,capacity=capacity,
                physical=dict(turn=turn["trajectory"][-1]["child"]["sha"],clinc=clinc["physical"],alarm=alarm["new"]),
                logical=dict(turn=vector_hash(sum(turn["table"],[])),clinc=clinc["decoded"],alarm=alarm["active"]))


def field(p,size,err):
    need(p["linear_dimension"]==size and p["rows"]==p["cols"]==1017,"operator extent")
    need(p["margin"]>.999 and 0.999<p["min_sv"]<=p["max_sv"]<1.001 and
         abs(p["condition"]*p["min_sv"]-p["max_sv"])<1e-10,"rank")
    need(0<err<=p["derived_bound"]<.003 and
         abs(p["derived_bound"]-12*p["row_error"]-p["measured_residual"])<1e-10,"calibration")
    need(p["absent_null_max"]<1e-10 and abs(p["missing_response"]-1)<1e-10,"partial observation")


def audit(d,t,ref):
    need(d["schema"]=="hia.child.v1" and t["schema"]=="hia.child.limit.v1" and
         d["code"]=={k:digest(HERE/k) for k in ("hia_child.py","hia_child_eval.py","hia_child_pft.py")} and
         t["source"]==digest(HERE/"hia_child_capacity.py"),"source")
    need(d["layout"]==LAYOUT and d["scale"]=="0.1B" and d["layers"]==24 and d["width"]==1024 and
         d["weights"]==100824092 and d["weight_bytes"]==403296368 and
         d["origin"]=="e9f36dae92ae1eee229e0b84f73c7b18c2114ef0076b1097ed5241764f7884d6" and
         d["positions"]==955980 and d["private_matrix_bytes"]==4194304 and not
         any(d[k] for k in ("real_dialogues","device_actions","production")),"scope")
    old=d["standalone"]
    for k,key in ref["physical"].items():
        need(old[k]["physical"]==key and old[k]["logical"]==ref["logical"][k] and
             old[k]["rows"]==LAYOUT[k][0] and old[k]["error"]<.001,"standalone")
    r=d["records"]
    need(d["sweeps"]==len(r)==13 and d["act"]==t["act"]==ref["act"],"extent")
    for name,row in r.items():
        need(row["act"]==ref["act"] and row["error"]<.001 and row["roles"]["reserve"]["active"]==0,"ACT or reserve")
    for group in (("blank","reset"),("add_alarm","parent_after","undo"),("child","reverse","replay"),
                  ("sibling","sibling_after")):
        need(all(r[x]==r[group[0]] for x in group),"physical restoration")
    need(r["child"]["model"]=="d66204974cf1bab90ca30d816392a446acdf4ce19eecd433996e69d513424bf6" and
         len({r[k]["model"] for k in ("blank","add_turn","add_clinc","add_alarm","child","sibling","shift")})==7,"distinct")
    stages=("add_turn","add_clinc","add_alarm","child","sibling")
    for i,role in enumerate(("turn","clinc","alarm")):
        first=r[stages[i]]["roles"][role]
        need(first["logical"]==ref["logical"][role] and all(r[k]["roles"][role]==first for k in stages[i:]),
             "invariant namespaced outputs")
    need(d["draft"]==ref["draft"] and
         [r[k]["roles"]["draft"]["logical"] for k in ("child","sibling")]==ref["slots"],"draft")
    need(d["edits"]==dict(parent_to_child=645288,parent_to_sibling=645288,between=10160) and
         d["impact"]["unprotected_changed"]==76593 and d["impact"]["simultaneous"]==1005,"scope witness")
    need(d["permutations"]==24 and d["order_digest"]==c.fp(list(permutations(("turn","clinc","alarm","draft"))))
         and len(d["rejected"])==5 and d["shift"]==dict(changed=38,probability_delta=0.),"controls")
    field(d["field"],955980,r["child"]["error"])
    need(t["size"]==[1017,1017] and t["rejected"]==[[1018,1],[1,1018]] and t["table"]==ref["capacity"] and
         t["max_pair_cosine_f32_dot"]<.500001,"capacity")
    field(t["field"],1034289,t["error"])
    return dict(sweeps=13,positions=955980,capacity=1034289,slot_inputs=d["draft"]["classes"],
                parent_to_child=d["edits"]["parent_to_child"])


if __name__=="__main__":
    root=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    d,t=[load(HERE/("hia_child_"+x+".json")) for x in ("results","capacity")]
    need(all(Path(k).name==k and digest(root/k)==v for k,v in d["pins"].items()),"inputs")
    ref=reference(root)
    print(audit(d,t,ref))
    changes=[(0,"records","reverse","model"),(0,"records","add_turn","roles","turn","raw"),
             (0,"records","parent_after","block"),(0,"draft","sequence"),(0,"field","linear_dimension"),
             (0,"impact","unprotected_changed"),(1,"size"),(1,"table")]
    for route in changes:
        sample=deepcopy([d,t])
        node=sample
        for key in route[:-1]:
            node=node[key]
        node[route[-1]]=None
        try:
            audit(*sample,ref)
        except ValueError:
            continue
        raise AssertionError("altered evidence accepted")
    print("altered records rejected",len(changes))
