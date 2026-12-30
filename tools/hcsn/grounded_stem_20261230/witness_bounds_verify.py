"""Replay archive and verify the sharp examples with independent labeled-row enumeration."""
from collections import defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
import json,sys
if __package__:
    from . import witness_bounds_eval as run
else:
    import witness_bounds_eval as run

w=run.wb
need=w.need
AGG="a7e33927d1d723fb314047eb56ae4e8ce2a972e15891058021710bcd27989635"


def direct():
    records=0
    for k in (2,3):
        for n in range(5):
            found=defaultdict(set)
            for streams in product(range(1<<n),repeat=k):
                sizes=tuple(s.bit_count() for s in streams)
                votes=[sum((s>>i)&1 for s in streams) for i in range(n)]
                for r in range(1,k+1):
                    found[(sizes,r)].add(sum(y>=r for y in votes))
                records+=1
            for (sizes,r),values in found.items():
                need((min(values),max(values))==w.interval(n,sizes,r),"labeled support")
    return records


def detail(data):
    source=data["source"]
    need(source["wrong_permitted"]==8 and source["no_permission"]==80,"denominators")
    need([q["denied_if_requested"] for q in source["independent_checks"]]==[80,66,28,26],"denied support")
    need([q["bad_offers_passing"] for q in source["omission"]]==[3,3,2],"omitted fields")
    scenarios=data["counterfactual"]["scenarios"]
    for fault,v in scenarios.items():
        need(v["copies_agree"]==10 and v["complete_pass"]==(10 if fault=="valid" else 0),"fault control")
        if "omit_one_pass" in v:
            need(v["omit_one_pass"]==10,"necessity")
    for key,h in data["validation"]["extreme_histograms"].items():
        n,r,_,k,side=key.split("_")
        single,_,accept=w.margins(h)
        need(len(single)==int(k) and sum(h)==int(n),"sharp histogram")
        need(accept[int(r)-1]==w.interval(int(n),single,int(r))[int(side=="hi")],"sharp margin")
    for arguments in ((2,(2,2,2),(0,0,0)),(3,(1,1,1),(1,1,0))):
        try:
            w.triple(*arguments)
        except ValueError:
            continue
        raise ValueError("infeasible overlaps accepted")
    need(w.gate_range((0,0),(0,0))==[None,None],"no denominator")
    need(w.gate_range((0,0),(0,1))==["0","0"] and w.gate_range((0,1),(0,0))==["1","1"],"endpoints")


def verify(folder=None):
    file=run.HERE/"witness_bounds_inputs.json"
    need(sha256(file.read_bytes()).hexdigest()==AGG,"aggregates")
    d=json.loads(file.read_bytes())
    if folder is not None:
        need(run.raw(folder)==d,"frozen row replay")
    observed=json.loads((run.HERE/"witness_bounds_results.json").read_bytes())
    new=json.loads(run.output(run.result(d)))
    # Only the illustrative iid upper limits use libm.
    for k,x in new["audit"]["hypothetical_iid_zero_95"].items():
        y=observed["audit"]["hypothetical_iid_zero_95"][k]
        need(abs(y-x)<1e-14,"iid limit")
        observed["audit"]["hypothetical_iid_zero_95"][k]=x
    need(new==observed,"aggregate result mismatch")
    detail(new)
    return dict(pinned_source=folder is not None,aggregate_sha=AGG,
                labeled_matrices=direct(),histograms=new["validation"]["histograms"],
                synthetic_mutations=new["counterfactual"]["mutations"],physical_actions=0)


if __name__=="__main__":
    need(len(sys.argv)<=2,"at most one original source directory")
    print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv)==2 else None),sort_keys=True))
