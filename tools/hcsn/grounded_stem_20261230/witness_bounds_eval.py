"""Frozen aggregate reconstruction and counterfactual receipt tests. Python 3.10+ stdlib."""
from collections import Counter
from hashlib import sha256
from itertools import combinations,product
from pathlib import Path
import json,sys
if __package__:
    from . import witness_bounds as wb,witness_bounds_model as model
else:
    import witness_bounds as wb,witness_bounds_model as model

HERE=Path(__file__).resolve().parent
need=wb.need
KEYS=("domain","venue","date","time","people","rooms","nights")
FULL=(1<<len(KEYS))-1
PINS={
    "booking_next_memory.jsonl":"2e318495df8e0f14f7d70d3421f08442ce70545bd9bdb1d8fd1fdde55ae1b996",
    "booking_next_reference.jsonl":"7740602a9cd42072390f0dcc4be4bb653b9e214069766e2092a734b8c509b580",
    "booking_next_results.json":"f5c4215a3c8cc806adae3b472faedd27e240727d24d3f3d08298a6e3514a4c82",
    "booking_next_desk_check.json":"b90d957320ba784f5b46bbf6b4121090d22659b08d8d334ecc4e0c36e2a8764b",
    "booking_next_seal.json":"1db88a49b26a52731247be2ccdd7a9f3bd853f71385742f47794b9e3e85602aa",
}


def raw(folder):
    def get(name):
        data=(folder/name).read_bytes()
        need(sha256(data).hexdigest()==PINS[name],"unexpected source "+name)
        if name.endswith(".jsonl"):
            return [json.loads(x) for x in data.splitlines()]
        return json.loads(data)
    seal=get("booking_next_seal.json")
    results=get("booking_next_results.json")
    check=get("booking_next_desk_check.json")
    pred=get("booking_next_memory.jsonl")
    refs=get("booking_next_reference.jsonl")
    need(results["predictions"]==PINS["booking_next_seal.json"] and results["reference"]==
         PINS["booking_next_reference.jsonl"] and seal["records"]["memory"]["sha256"]==
         PINS["booking_next_memory.jsonl"],"public attribution")
    hist=Counter()
    good=[]
    missing=[]
    active=Counter()
    for i,(x,r) in enumerate(zip(pred,refs,strict=True)):
        y=r["expected"]
        need(r["row"]==i and type(x["commit"]) is type(y["commit"]) is bool,"row integrity")
        diff=sum((1<<j) for j,k in enumerate(KEYS) if x[{"domain":"intent","venue":"name"}.get(k,k)]!=y[k])
        hist[y["commit"],x["commit"],diff]+=1
        if y["commit"]:
            if x["commit"] and not diff:
                good.append(i)
                active.update(k for k in KEYS if y[k] is not None)
            else:
                missing.append(i)
    need(sorted(check["saved"])==good and sorted(check["missing_authorized"])==missing,"receipt check")
    counts=results["scores"]["memory"]["all"]
    need(counts["size"]==144 and counts["permit"]==64 and counts["deny"]==80 and
         counts["correct_offer"]==10 and counts["wrong_offer"]==8 and counts["miss"]==46
         and check["initial"]==dict(save=10,mismatch=8,declined_or_changed=39,not_requested=87),
         "score totals")
    return dict(schema="witness.input.v1",pins=PINS,fields=list(KEYS),
                histogram=[[*k,v] for k,v in sorted(hist.items())],active_in_saved=dict(active))


def masks(bits):
    return [k for j,k in enumerate(KEYS) if bits&(1<<j)]


def unique_minimum(errors):
    feasible=[z for z in range(FULL+1) if all(z&bad for bad in errors)]
    cost=min(z.bit_count() for z in feasible)
    best=[z for z in feasible if z.bit_count()==cost]
    need(len(best)==1,"multiple minima")
    return best[0]


def coverage_votes():
    # Every observed error is a singleton among three fields. One corrupt domain may flip every vote it owns.
    cases={}
    for groups,r in [("ab",2),("abc",3),("abc",2),("aab",3),("aab",2)]:
        k=len(groups)
        for f in (0,1):
            faults=[set(x) for q in range(f+1) for x in combinations(sorted(set(groups)),q)]
            live=all(sum(g not in bad for g in groups)>=r for bad in faults)
            costs=[]
            for scopes in product(range(8),repeat=k):
                safe=True
                for bad in faults:
                    for bit in (1,2,4):
                        reject=sum(g not in bad and bool(s&bit) for s,g in zip(scopes,groups,strict=True))
                        if k-reject>=r:
                            safe=False
                if safe:
                    costs.append(sum(s.bit_count() for s in scopes))
            cases[f"{groups}_r{r}_f{f}"]=dict(available=live,safe_count=len(costs),total=8**k,
                min_checks_for_safety=min(costs,default=None),
                min_for_both=min(costs,default=None) if live else None)
    need(cases["abc_r2_f1"]["min_for_both"]==9 and cases["aab_r2_f1"]["min_for_both"] is None,"domains")
    return cases


def evidence(data):
    need(data["pins"]==PINS and tuple(data["fields"])==KEYS,"profile")
    rows=[]
    for permit,request,diff,n in data["histogram"]:
        need(type(permit) is type(request) is bool and type(diff) is type(n) is int
             and 0<=diff<=FULL and n>0,"row")
        rows.extend([(permit,request,diff)]*n)
    permits=[d for a,_,d in rows if a]
    requests=[d for a,b,d in rows if a and b]
    denied=[d for a,b,d in rows if not a]
    unauthorized=sum(int(b) for a,b,d in rows if not a)
    need((len(rows),len(permits),len(denied),len(requests),unauthorized)==(144,64,80,18,0),"support")
    need((permits.count(0),requests.count(0),denied.count(0))==(16,10,26),"truth")
    errors=[d for d in requests if d]
    affected=Counter(errors)
    need(affected=={2:3,8:3,16:2},"observed singleton errors")
    cover=unique_minimum(errors)
    same=unique_minimum([d for d in permits if d])
    need(cover==same==26,"minimum")
    def summary(scope):
        return dict(scope=masks(scope),
                    bad_offers_passing=sum(not d&scope for d in errors),
                    denied_if_requested=sum(not d&scope for d in denied))
    # The first two channels simply echo the candidate, while the last can be the independent reference.
    contrasts={}
    for k,r,truth in [(2,2,0),(3,3,0),(3,2,1),(3,3,1),(3,2,2),(2,2,1)]:
        passes=[d for d in requests if (k-truth)+truth*int(not d)>=r]
        contrasts[f"{r}_of_{k}_truth_{truth}"]=dict(accepted=len(passes),
            good=passes.count(0),bad=len(passes)-passes.count(0))
    return dict(size=len(rows),requested=len(requests),active_true=requests.count(0),wrong_permitted=len(errors),
        withheld_permit=len(permits)-len(requests),withheld_state_correct=permits.count(0)-requests.count(0),
        no_permission=len(denied),no_permission_requested=unauthorized,
        observed_error_fields={masks(bit)[0]:n for bit,n in affected.items()},
        minimum_offer=masks(cover),minimum_all_authorized_wrong=masks(same),
        omission=[summary(cover^bit) for bit in sorted(affected)],
        independent_checks=[summary(s) for s in (0,1,cover,FULL)],
        echoed_channels=contrasts,active_cells=data["active_in_saved"])


def result(data):
    return dict(schema="witness.bounds.v1",source=evidence(data),finite=wb.examples(),
        dependence=wb.dependence_scenarios(),votes=coverage_votes(),counterfactual=model.tests(KEYS),validation=wb.exhaustive(),
        audit=wb.sampling(),ocr_results_used=False,speech_results_used=False,external_actions=0)


def output(d):
    return json.dumps(d,sort_keys=True,indent=2,allow_nan=False)+"\n"


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=="--aggregate":
        print(output(raw(Path(sys.argv[2]))),end="")
    else:
        need(len(sys.argv)==1,"usage")
        print(output(result(json.loads((HERE/"witness_bounds_inputs.json").read_bytes()))),end="")
