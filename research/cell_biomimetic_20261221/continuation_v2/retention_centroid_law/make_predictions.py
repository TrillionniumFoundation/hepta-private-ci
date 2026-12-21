"""Exact continuous-companion predictions. No experiment input, RNG, fit or native."""
import argparse,csv,hashlib,itertools,json,math,time
from fractions import Fraction as F
from pathlib import Path
Q=1<<24
TIMES=(0,1,31,127,511)
DELTA=F(2,Q)+F(1,1<<49)
FEATURE_ERROR=F(1,2*Q)+F(1,1<<51)
R_BAR=F(27,8192)
R_MAX=F(9,256)
A=((F(1),F(0)),(F(0),F(1)),(F(1,2),F(-1,2)),(F(1,2),F(1,2)))
MU=((F(-3,4),F(-3,4)),(F(3,4),F(-3,4)),(F(-3,4),F(3,4)))
V=(1,1,-1,-1)
C=tuple(tuple(sum(row[k]*mu[k] for k in range(2)) for row in A) for mu in MU)
CENTROID=(C,(F(-27,32),)*3)
STRUCTURAL=(((F(0),)*4,(F(9,4),F(0),F(9,4),F(0)),
             (F(0),F(3,8),F(0),F(3,8))),(F(0),F(-27,32),F(9,64)))
EXPECTED_CENTROID={(0,1):F(3,16),(0,2):F(-9,16),(1,0):F(3,16),
                   (1,2):F(3,8),(2,0):F(-9,16),(2,1):F(3,8)}
EXPECTED_STRUCTURAL={(0,1):F(9,32),(0,2):F(3,64),(1,0):F(9,32),
                     (1,2):F(3,64),(2,0):F(3,64),(2,1):F(129,64)}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def fraction_json(value):
    if not isinstance(value,F):raise TypeError(type(value).__name__)
    return {"numerator":str(value.numerator),"denominator":str(value.denominator),
            "float_preview":float(value)}
def dump(path,value):
    text=json.dumps(value,default=fraction_json,sort_keys=True,indent=2,allow_nan=False)+"\n"
    require(len(text.encode())<480000,"scientific JSON blob cap")
    path.write_text(text,encoding="utf-8")
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def score(head,x):
    w,b=head
    return tuple(b[i]+sum(w[i][j]*x[j] for j in range(4)) for i in range(3))
def corner_checks(name,head,expected,out):
    rows=[];minimum={};ranges=[[None,None] for _ in range(3)]
    w,b=head
    require(all((v*Q).denominator==1 and abs(v)<=8 for row in w for v in row),"exact Q24 weights")
    require(all((v*Q).denominator==1 and abs(v)<=8 for v in b),"exact Q24 bias")
    for truth,rival in itertools.permutations(range(3),2):
        values=[]
        for noise in itertools.product((F(-1,2),F(1,2)),repeat=5):
            nuisance=noise[0];epsilon=noise[1:]
            x=tuple(C[truth][j]+nuisance*V[j]+epsilon[j] for j in range(4))
            scores=score(head,x);gap=scores[truth]-scores[rival]
            require(max(map(abs,x))<=F(7,4),"nominal input bound")
            winner=max(range(3),key=lambda k:scores[k])  # stable tie order H,W,R
            if name=="centroid":
                if truth==1:require(winner==1,"all nominal WRITE recognized")
                if truth in (0,2):require(winner!=1,"no nominal false WRITE")
            else:require(winner==truth,"structure-aware robust true winner")
            for k,s in enumerate(scores):
                ranges[k][0]=s if ranges[k][0] is None else min(ranges[k][0],s)
                ranges[k][1]=s if ranges[k][1] is None else max(ranges[k][1],s)
            values.append(gap)
            rows.append({"head":name,"truth":truth,"rival":rival,"n":str(nuisance),
             **{f"epsilon{j}":str(epsilon[j]) for j in range(4)},
             "score_truth":str(scores[truth]),"score_rival":str(scores[rival]),
             "margin":str(gap),"winner":winner})
        require(len(values)==32 and min(values)==expected[(truth,rival)],"exact directed minimum")
        minimum[f"{truth}>{rival}"]=min(values)
    require(len(rows)==192,"six directions times32 corners")
    if name=="structural":
        require(ranges==[[F(0),F(0)],[F(-207,32),F(153,32)],[F(-51,64),F(51,64)]],"structural score intervals")
        for (truth,rival),margin in expected.items():
            pair_l1=sum(abs(w[truth][j]-w[rival][j]) for j in range(4))
            require(margin>pair_l1*FEATURE_ERROR+F(2,Q),"input plus two native truncations cannot flip")
        for k in range(3):
            err=sum(map(abs,w[k]))*FEATURE_ERROR+F(1,Q)
            require(max(map(abs,ranges[k]))+err<8,"native output domain margin")
    path=out/(name+"_corners.csv")
    with path.open("x",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    require(path.stat().st_size<480000,"corner blob cap")
    return {"head":name,"directed_comparisons":192,"distinct_true_class_noise_configurations":96,
      "minimum_margins":minimum,"score_ranges":ranges,"weights":w,"bias":b,
      "Q24_coefficients_exact":True,"native_executed":False}
def shared_survival(t):
    value=sum((F((-1)**k*math.comb(t,k),3*k+1)*R_MAX**k for k in range(t+1)),F(0))
    return F(5,8)+F(3,8)*value
def clip01(x):return max(F(0),min(F(1),x))
def prediction(t):
    iid=(1-R_BAR)**t;shared=shared_survival(t)
    lo=(F(3,4)-DELTA)**4/96;hi=(F(3,4)+DELTA)**4/96
    err_iid=t*max(hi-R_BAR,R_BAR-lo)
    err_shared=DELTA/2 if t else F(0)
    require(0<=iid<=shared<=1,"continuous probabilities/Jensen")
    if t in (0,1):require(iid==shared,"zero/one-step exact equality")
    return {"T_hold_events":t,"N_including_initial_write":t+1,
      "continuous_r_bar":R_BAR,"continuous_r_max":R_MAX,
      "iid":{"survival":iid,"expected_nmse":1-iid,
             "q24_survival_error_bound":err_iid,
             "q24_survival_lower":clip01(iid-err_iid),"q24_survival_upper":clip01(iid+err_iid)},
      "shared":{"survival":shared,"expected_nmse":1-shared,
                "q24_survival_error_bound":err_shared,
                "q24_survival_lower":clip01(shared-err_shared),"q24_survival_upper":clip01(shared+err_shared)},
      "q24_delta_with_raw_formation_budget":DELTA,
      "q24_mean_reset_rate_lower":lo,"q24_mean_reset_rate_upper":hi,
      "expected_state_microcommands_both_conditions":5+2*t*R_BAR,
      "q24_expected_state_microcommands_lower":5+2*t*lo,
      "q24_expected_state_microcommands_upper":5+2*t*hi,
      "both_slots_equal_at_completed_macro_boundaries":True,
      "normalization_payload_variance":F(2049,6144),
      "model":"continuous companion; not exact finite-PRNG law",
      "native_calls":0,"fits":0}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args();require(not args.out.exists(),"create-only analytic output")
    args.out.mkdir(parents=True)
    wall=time.perf_counter_ns();cpu=time.process_time_ns()
    require(all(sum(v*v for v in c)==F(27,16) for c in C),"equal centroid norms")
    require(F(3,4)**4/96==R_BAR and F(3,4)**3/12==R_MAX,"integrated reset law constants")
    heads=[corner_checks("centroid",CENTROID,EXPECTED_CENTROID,args.out),
           corner_checks("structural",STRUCTURAL,EXPECTED_STRUCTURAL,args.out)]
    dump(args.out/"CORNER_SUMMARY.json",heads)
    summaries=[]
    for t in TIMES:
        p=prediction(t);dump(args.out/f"PREDICTION_T{t:03d}.json",p)
        summaries.append({"T":t,"iid_survival_preview":float(p["iid"]["survival"]),
           "shared_survival_preview":float(p["shared"]["survival"]),
           "iid_nmse_preview":float(p["iid"]["expected_nmse"]),
           "shared_nmse_preview":float(p["shared"]["expected_nmse"]),
           "microcommands_preview":float(p["expected_state_microcommands_both_conditions"])})
    report={"status":"PASS_EXACT_CONTINUOUS_COMPANION_AND_CORNER_CHECKS",
      "analysis_timing":"new analysis after main experiment started; no scientific results read in this analysis",
      "times":list(TIMES),"corner_comparisons_per_head":192,"total_corner_comparisons":384,
      "prediction_preview_not_exact_serialization":summaries,
      "fits":0,"rng_draws":0,"native_calls":0,"experiment_data_read":False,
      "primary_protocol_modified":False,
      "wall_ns":time.perf_counter_ns()-wall,"process_cpu_ns":time.process_time_ns()-cpu,
      "limits":["continuous companion, not finite-PRNG exact law",
                "moment prediction differs from finite-sample realized MSE",
                "structure-aware head uses known generator priors, not learned",
                "no assurance under sensor noise amplitude3/4",
                "microcommands omit head/margin/owner/transport costs"]}
    dump(args.out/"RESULT.json",report)
    files=[{"path":p.name,"bytes":p.stat().st_size,"sha256":sha(p)} for p in sorted(args.out.iterdir()) if p.is_file()]
    dump(args.out/"MANIFEST.json",{"files":files})
    print(json.dumps(report,sort_keys=True),flush=True)
if __name__=="__main__":main()
