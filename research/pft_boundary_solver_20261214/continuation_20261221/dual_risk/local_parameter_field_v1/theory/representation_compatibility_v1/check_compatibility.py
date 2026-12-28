"""Exact finite-representation compatibility audit; no model or solver calls."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import hashlib, json, math, struct, sys, time

FIELD_SHA = "14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c"

def audit(rows, labels, vocab, threshold=Fraction(951,1000)):
    if not isinstance(vocab,int) or not 2 <= vocab <= 2147483647:
        raise ValueError("vocabulary")
    if not isinstance(threshold,Fraction) or not 0 < threshold <= 1:
        raise ValueError("exact probability threshold")
    if not 1 <= len(rows) <= 512 or len(rows)!=len(labels):
        raise ValueError("bounded matched rows")
    d=len(rows[0])
    if not 1<=d<=4096 or len(rows)*d>2097152:
        raise ValueError("dimension")
    groups={}
    for index,(row,label) in enumerate(zip(rows,labels)):
        if len(row)!=d or isinstance(label,bool) or not isinstance(label,int) or not 0<=label<vocab:
            raise ValueError("row or label")
        key=[]
        for x in row:
            x=float(x)
            if not math.isfinite(x):
                raise ValueError("finite F32")
            try: f32=struct.unpack("<f",struct.pack("<f",x))[0]
            except (OverflowError,struct.error): raise ValueError("finite F32")
            if x!=f32:
                raise ValueError("exact F32")
            key.append(0.0 if x==0.0 else x)
        key=tuple(key)
        item=groups.setdefault(key,{"counts":Counter(),"rows":[]})
        item["counts"][label]+=1; item["rows"].append(index)
    sup=Fraction(1); attained=True; argmax_max=0; entropy=0.; report=[]
    for key,item in groups.items():
        counts=item["counts"]; total=sum(counts.values())
        factor=Fraction(1)
        for n in counts.values():
            factor *= Fraction(n,total)**n
            entropy += n*(math.log(total)-math.log(n))
        sup*=factor
        attained &= len(counts)==vocab
        argmax_max+=max(counts.values())
        report.append({"rows":item["rows"],"counts":{str(k):v for k,v in sorted(counts.items())},
                       "probability_sup_num":str(factor.numerator),
                       "probability_sup_den":str(factor.denominator),
                       "center_is_zero":all(x==0 for x in key)})
    feasible=threshold<sup or (threshold==sup and attained)
    return {"rows":len(rows),"groups":report,"group_count":len(groups),
            "probability_sup_num":str(sup.numerator),"probability_sup_den":str(sup.denominator),
            "sup_attained_by_finite_logits":bool(attained),
            "finite_unrestricted_readout_feasible":bool(feasible),
            "rank_one_weight_construction_nonzero_centers":all(not g["center_is_zero"] for g in report),
            "max_greedy_correct":argmax_max,"all_greedy_feasible":argmax_max==len(rows),
            "loss_inf_float_for_display":entropy}

def logsigmoid(x):
    return -max(-x,0.)-math.log1p(math.exp(-abs(x)))

def main():
    start=time.monotonic(); cpu=time.process_time(); checks=[]
    def check(name,ok,detail=None):
        checks.append({"name":name,"passed":bool(ok),"detail":detail})
    def fraction(a):
        return Fraction(int(a["probability_sup_num"]),int(a["probability_sup_den"]))
    fixtures=[
       ("single",[[1.]], [0],3,Fraction(1),False,True,1),
       ("same_label",[[1.],[1.]], [0,0],3,Fraction(1),False,True,2),
       ("binary_conflict",[[1.],[1.]], [0,1],2,Fraction(1,4),True,False,1),
       ("missing_class_conflict",[[1.],[1.]], [0,1],3,Fraction(1,4),False,False,1),
       ("unequal_counts",[[1.],[1.],[1.]], [0,0,1],3,Fraction(4,27),False,False,2),
       ("two_groups",[[1.],[1.],[2.],[2.],[2.]], [0,1,0,0,1],3,Fraction(1,27),False,False,3)]
    for name,rows,labels,v,p,attained,feas,greedy in fixtures:
        a=audit(rows,labels,v)
        check(name+"_rational",fraction(a)==p)
        check(name+"_attainment",a["sup_attained_by_finite_logits"]==attained)
        check(name+"_threshold",a["finite_unrestricted_readout_feasible"]==feas)
        check(name+"_greedy",a["max_greedy_correct"]==greedy)
    check("binary_equal_boundary",audit([[1.],[1.]],[0,1],2,Fraction(1,4))["finite_unrestricted_readout_feasible"])
    check("three_class_equal_boundary",not audit([[1.],[1.]],[0,1],3,Fraction(1,4))["finite_unrestricted_readout_feasible"])
    check("strictly_below_sup",audit([[1.],[1.]],[0,1],3,Fraction(1,5))["finite_unrestricted_readout_feasible"])
    check("signed_zero_equivalence",audit([[0.],[-0.]],[0,1],2)["group_count"]==1)
    check("zero_rank_one_exclusion",not audit([[0.]],[0],2)["rank_one_weight_construction_nonzero_centers"])
    for name,rows,labels in [("nan",[[float("nan")]],[0]),("infinity",[[float("inf")]],[0]),
                            ("non_F32",[[1./3.]],[0]),("label_float",[[1.]],[0.5]),
                            ("unequal_dimension",[[1.],[1.,2.]],[0,1])]:
        try: audit(rows,labels,3)
        except ValueError: ok=True
        else: ok=False
        check(name+"_rejected",ok)
    # An independent rational simplex enumeration includes its boundary.
    best=Fraction(0); arg=None
    for k in range(121):
        for j in range(121-k):
            p0,p1=Fraction(k,120),Fraction(j,120)
            value=p0*p0*p1
            if value>best: best,arg=value,(k,j,120-k-j)
    check("independent_simplex_grid_unequal_counts",best==Fraction(4,27),{"arg_counts":arg})
    # For fixed margin difference c, offsets enumerate non-optimal readouts.
    for c in (0.,.1,1.,3.,10.):
        upper=2*logsigmoid(c/2)
        for shift in (-100.,-10.,-3.,-.25,0.,.25,3.,10.,100.):
            value=logsigmoid(c/2+shift)+logsigmoid(c/2-shift)
            check(f"pair_lipschitz_{c}_{shift}",value<=upper+1e-14)
        check(f"pair_symmetric_attainment_{c}",abs(2*logsigmoid(c/2)-upper)<1e-15)
    field=Path(sys.argv[1]); blob=field.read_bytes()
    if hashlib.sha256(blob).hexdigest()!=FIELD_SHA: raise ValueError("FIELD source differs")
    import numpy as np
    with np.load(field,allow_pickle=False) as z:
        centers=z["centers"]; labels=z["labels"]
    if centers.dtype!=np.float32 or labels.dtype.kind not in "iu": raise ValueError("stored input dtype")
    real=audit(centers.tolist(),[int(x) for x in labels],50304)
    check("real_saved_33_rows",real["rows"]==33)
    check("real_saved_distinct",real["group_count"]==33)
    check("real_saved_nonzero",real["rank_one_weight_construction_nonzero_centers"])
    check("real_saved_necessary_compatibility",real["finite_unrestricted_readout_feasible"] and real["all_greedy_feasible"])
    result={"schema":"representation_compatibility_checks_v1",
            "passed":sum(c["passed"] for c in checks),"total":len(checks),"checks":checks,
            "real_cached_teacher":real,"field_sha256":FIELD_SHA,
            "new_model_calls":0,"new_data_draws":0,"fit_calls":0,
            "all_claims_scope":"fixed deterministic F32 representation; finite unrestricted logits; rank-one requires nonzero centers",
            "wall_seconds":time.monotonic()-start,"cpu_seconds":time.process_time()-cpu}
    out=Path(sys.argv[2]);out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists(): raise FileExistsError(out)
    out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print(json.dumps({"passed":result["passed"],"total":result["total"],"wall_seconds":result["wall_seconds"]}))
    if result["passed"]!=result["total"]: raise SystemExit(1)
if __name__=="__main__": main()
