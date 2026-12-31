"""Compare transport bounds, codeword test and retained full-network receipts."""
from pathlib import Path
import json,sys,hashlib
from fractions import Fraction as F
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/"joint_transport")]
from interval import I
from patch import GAIN,BIAS,need
from proof import check

def get(name):return json.loads((D/name).read_text())

def audit():
    base,second=get("FIRST.json"),get("DENSE.json")
    ideal=get("IDEAL.json")
    cal,match=get("STABLE.json"),get("MATCHING.json")
    need(ideal==check())
    # For the correctly normalized triple query weights, h mismatched query
    # bits give mask <= 128^(1-6h) (when h>0). Bound leakage of 127 other codes.
    budget=F(129,128)*GAIN*5*2*20
    miss=budget*127*F(1,128**5)
    decay=I(4).expneg().h**7
    other=budget*(128+F(127,128**5))*decay
    bias=F(129)*GAIN*F(BIAS)*F(8,5)*decay
    lower=F(ideal["lower_bound"])-miss
    need(lower>F(7,5) and other+bias<F(1,1000))
    for z in [base,second]:
        need(z["source34"]==match["target"] and z["original_layers"]==38)
        need(z["parameters"]==996692508 and z["tensors"]==320 and z["checked_registry_matrices"]==6)
        need(z["slot"]==[1,1,4] and z["requests"]==123 and z["authority"]=="DENY_ALL")
        for arm,stats in z["arms"].items():
            ok=True
            for subset,n in (("target",60),("other",37),("unused",26)):
                r=stats[subset]
                need(r["n"]==n and r["values"]==n*28)
                if subset=="unused":
                    need("errors" not in r)
                    ok&=r["abs_max"]<.01
                else:ok&=r["abs_min"]>.9 and not r["errors"]
            need(ok==stats["passes_prior_thresholds"])
    for k in ("base_nominal","base_2"):need(base["arms"][k]==second["arms"][k])
    need(base["request_digest"]==second["request_digest"])
    for k in ("nobias","unit","guard"):need(cal[k]["edits"]==second["edits"][k])
    need(match["stale_split_rejected"])
    for mode in ("nominal","0","2","mixed"):
        r=cal["guard"]["matching"][mode]
        need(r["count"]==71680 and r["readback"]==match["target"] and not r["errors"])
    return dict(ideal_corrected_margin_after_off_query_lower=float(lower),
                ideal_unmatched_query_magnitude_upper=float(miss),
                ideal_foreign_type_magnitude_upper=float(other+bias),
                applies_to_all_38_layers=False,
                same_requests_and_base_outputs=True,physical_edits_equal=True,
                edited_values=sum(t["changed_values"] for t in cal["guard"]["edits"].values()),
                initial_success=[k for k,t in base["arms"].items() if t["passes_prior_thresholds"]],
                second_success=[k for k,t in second["arms"].items() if t["passes_prior_thresholds"]])

if __name__=="__main__":print(json.dumps(audit(),sort_keys=True,indent=2))
