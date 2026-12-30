"""Independent standard-library receipt audit. This does not run the VM."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
if __package__:
    from . import hia_draft as d, hia_draft_cases as c
else:
    import hia_draft as d, hia_draft_cases as c

HERE=Path(__file__).resolve().parent
need=c.need


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def reference():
    rows=list(c.cases())
    answers=[c.rule(*x) for x in rows]
    events=list(c.mixed())
    observed=c.history(events)
    reach={0}
    for n in range(1440):
        a,_=d.step(0,"draft",n)
        b,_=d.step(a,"ask")
        reach.update((a,b))
        need(d.decode(a)==(n,False) and d.decode(b)==(n,True),"decode")
    need(len(reach)==2881,"reachability")
    signs=c.signatures()
    full=c.full_digest(d.step)
    return dict(full=full,signatures=c.fp(signs),classes=(rows,answers,256),stream=(events,observed,64))


def audit(x,owner,ref):
    need(x["schema"]=="hia.draft.v1" and x["pins"]=="36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48"
         and not any((x["production"],x["device_actions"],x["real_dialogues"],owner["device_actions"])),"scope")
    need(x["kernel"]==c.fp(d.functions()) and x["code"]=={k:digest(HERE/k) for k in
         ("hia_draft.py","hia_draft_cases.py","hia_draft_eval.py")},"code")
    need(x["core"]==[dict(bytes=7281,digest="396e1bf9a7401e86b53aff540995cd2943ad1e9900acdccd2c6c66573e62f5fc"),
                     dict(bytes=94074,digest="aa5581059c6b3c44fbfd94c200216b571927e85c902b716ad54606312dfd5d8a"),
                     dict(bytes=24997,digest="f7951736cb305659888a16973f07e91c056a39e5105c9a30ced17371f25b81ca")],"programs")
    need(x["reached"]==x["distinguished"]==2881 and x["signatures"]==ref["signatures"],"lower bound")
    need(x["full"]["elapsed_ns"]>0 and {k:v for k,v in x["full"].items() if k!="elapsed_ns"}==ref["full"],
         "concrete pairs")
    for field in ("classes","stream"):
        rows,results,width=ref[field]
        n=x[field]
        b=n["cost"]
        need(n["inputs"]==c.fp(rows) and n["outputs"]==c.fp(results) and
             n["proposals"]==sum(v!=1440 for _,v in results),"outcomes")
        need(b["rows"]==len(rows) and b["calls"]==(len(rows)+width-1)//width and b["padding"]==-len(rows)%width
             and b["ticks"]==b["calls"]*b["peak"] and b["peak"]==2+78*width and b["elapsed_ns"]>0,"cost")
    need(x["invalid"]==dict(inputs=c.fp(list(c.invalid())),vm=62,python=20),"invalid")
    need(owner["source"]==digest(HERE/"hia_draft_owner.py") and owner["cases"]==
         [dict(minute=n,issued=1,stale=7,after_failure=0,after_fresh_consent=1,
               pure_call_repeats=True,aba_blocked=True,invalid_cleared=True) for n in (0,719,1439)],"owner")
    return dict(states=x["reached"],concrete=x["full"]["rows"],vm_independent=x["classes"]["cost"]["rows"],
                vm_chain=x["stream"]["cost"]["rows"],proposals=x["stream"]["proposals"])


if __name__=="__main__":
    result=json.loads((HERE/"hia_draft_results.json").read_bytes())
    owner=json.loads((HERE/"hia_draft_owner.json").read_bytes())
    ref=reference()
    print(audit(result,owner,ref))
    changes=[(0,"kernel"),(0,"classes","outputs"),(0,"stream","cost","padding"),(0,"stream","proposals"),
             (0,"signatures"),(0,"full","rows"),(0,"invalid","vm"),(1,"cases",0,"issued")]
    for route in changes:
        sample=deepcopy([result,owner])
        node=sample
        for key in route[:-1]:
            node=node[key]
        node[route[-1]]=None
        try:
            audit(*sample,ref)
        except ValueError:
            continue
        raise AssertionError("modified receipt")
    print("altered records rejected",len(changes))
