"""Eight fixed algebraic selection examples; no NDU root, model or owner calls."""
from fractions import Fraction as F
from pathlib import Path
import argparse,hashlib,itertools,json,os,signal,sys,time
NAMES=("exact_tie_direction","unique_root_nonsmooth_child","rounded_point_argmax",
       "unknown_active_not_exact_tie","strict_interval_winner",
       "nonmonotone_continuation","legal_information_coupling","root_subset_pruning")
class Deadline(BaseException): pass
def pin(raw): return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def serial(x):
    if type(x) is F: return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
    if isinstance(x,dict): return {k:serial(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [serial(v) for v in x]
    return x
def evaluate_cases(rows):
    def keep(name,ok,data):
        if not ok: raise AssertionError(name)
        rows.append({"name":name,"passed":True,**serial(data)})
    half=F(1,2); eps=F(1,2**56)
    steps=(F(1,16),F(1,256),F(1,65536))
    base=-half
    right=[(max(base+t/2,base-t/2)-base)/t for t in steps]
    left=[(max(base-t/2,base+t/2)-base)/t for t in steps]
    keep(NAMES[0],right==left==[half]*3 and -half!=half,
         {"positive_t":steps,"right_direction":right,"negative_direction":left,
          "wrong_tie_break_branch_direction":-half,
          "known_active_derivative_interval":[F(49,100),F(51,100)]})
    root_plus=[(max(-1+t,-1-t)/2-base)/t for t in steps]
    root_minus=[(max(-1-t,-1+t)/2-base)/t for t in steps]
    keep(NAMES[1],root_plus==root_minus==[half]*3,
         {"root_action_count":1,"positive_direction":root_plus,
          "negative_direction":root_minus,"single_linear_gradient_exists":False})
    qa,qb=-half+eps,-half
    fa,fb=float(qa),float(qb)
    chosen=max(("B","A"),key=lambda name:{"A":fa,"B":fb}[name])
    keep(NAMES[2],qa>qb and fa==fb==-.5 and chosen=="B",
         {"exact_values":{"A":qa,"B":qb},"exact_gap":qa-qb,
          "binary64_points":{"A":fa,"B":fb},"point_choice":chosen,
          "actual_optimal_direction":half,"point_branch_direction":-half,
          "binary64_value_conversions":2})
    epsilon=F(1,16)
    values={"A":F(-1),"B":-1-epsilon}
    ranges={"A":(F(-1),F(-1)),"B":(-1-epsilon,F(-1))}
    derivatives={"A":F(0),"B":F(100)}
    lower=max(x[0] for x in ranges.values())
    possible=[k for k,x in ranges.items() if x[1]>=lower]
    active=[k for k,v in values.items() if v==max(values.values())]
    wrong=max(derivatives[k] for k in possible)
    actual=max(derivatives[k] for k in active)
    hull=(min(derivatives[k] for k in possible),max(derivatives[k] for k in possible))
    keep(NAMES[3],possible==["A","B"] and active==["A"] and wrong==100 and actual==0 and hull[0]<=actual<=hull[1],
         {"values":values,"value_intervals":ranges,"possible_active":possible,
          "exact_active":active,"wrong_max_possible":wrong,"actual_direction":actual,"safe_hull":hull})
    intervals={"A":(F(-1001,1000),F(-999,1000)),
               "B":(F(-1101,1000),F(-1099,1000))}
    margin=intervals["A"][0]-intervals["B"][1]
    radius=margin/F(5); step=F(1,1000)
    keep(NAMES[4],margin==F(49,500) and step<radius and margin-5*step>0,
         {"value_intervals":intervals,"certified_winner":"A",
          "gap_lower":margin,"assumed_lipschitz_sum":F(5),
          "open_radius_bound":radius,"declared_inside_step":step})
    s5=(F(559,250),F(9,4)); s481=(F(2193,100),F(5483,250))
    sqrt_bounds=(s5[0]**2<5<s5[1]**2 and s481[0]**2<481<s481[1]**2)
    higher_child=(F(5,2)-F(3,2)*s5[1],F(5,2)-F(3,2)*s5[0])
    lower_child=((49-3*s481[1])/20,(49-3*s481[0])/20)
    gap_lower=lower_child[0]-higher_child[1]
    keep(NAMES[5],sqrt_bounds and gap_lower==F(71,5000)>0,
         {"beta":3,"probabilities":[F(1,2)]*2,"fixed_child":F(-1),
          "higher_child":F(0),"lower_child":F(-1,10),
          "phi_higher_child_interval":higher_child,"phi_lower_child_interval":lower_child,
          "phi_gap_strict_lower":gap_lower,"root_prefers_lower_child":True,"common_increasing_H_preserves_order":True,
          "local_child_prefers_zero":True,"automatic_time_consistency":False,
          "square_root_evaluations":0})
    menu=(F(0),F(-1,10))
    per_mark=list(itertools.product(menu,repeat=2))
    legal_shared=[x for x in per_mark if x[0]==x[1]]
    policies=list(itertools.product(("A","B"),repeat=2))
    stationary=[x for x in policies if x[0]==x[1]]
    keep(NAMES[6],len(per_mark)==4 and len(legal_shared)==2 and len(stationary)==2,
         {"naive_per_mark_assignments":per_mark,"same_observation_legal":legal_shared,
          "distinct_history_policies":policies,"shared_state_compatible":stationary,
          "unobserved_mark_policy_branching_allowed":False})
    incumbent=F(-1); upper_bad=-1-epsilon; upper_equal=F(-1)
    keep(NAMES[7],upper_bad<incumbent and not upper_equal<incumbent,
         {"incumbent_root_lower":incumbent,"pruned_subset_root_upper":upper_bad,
          "equal_upper_retained":upper_equal,"pruning_is_at_root_not_child_value":True})

def main():
    began=time.perf_counter()
    ap=argparse.ArgumentParser()
    ap.add_argument("--freeze-sha256",required=True);ap.add_argument("--output",required=True)
    args=ap.parse_args();here=Path(__file__).resolve().parent
    if not __debug__: raise ValueError("assertions enabled")
    fraw=(here/"SOURCE_FREEZE.json").read_bytes();f=json.loads(fraw)
    if pin(fraw)["sha256"]!=args.freeze_sha256: raise ValueError("explicit source freeze")
    names={"verify_optimal_branch_cases.py","OPTIMAL_RECURSIVE_DIRECTIONAL_DERIVATIVES_ZH.md"}
    if f["schema"]!="hepta.optimal-branch-exact-source.v1" or set(f["files"])!=names: raise ValueError("closed two-file freeze")
    before={n:pin((here/n).read_bytes()) for n in names}
    if before!=f["files"]: raise ValueError("source pin")
    if hasattr(os,"sched_getaffinity"):
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    descriptor=os.open(args.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    rows=[];fatal=None
    def deadline(signum,frame): raise Deadline("five-second finite-algebra deadline")
    signal.signal(signal.SIGALRM,deadline);signal.alarm(5)
    try: evaluate_cases(rows)
    except BaseException as error: fatal={"type":type(error).__name__,"message":str(error)}
    finally: signal.alarm(0)
    after={n:pin((here/n).read_bytes()) for n in names}
    passed=fatal is None and tuple(x["name"] for x in rows)==NAMES and before==after
    report={"schema":"hepta.optimal-branch-exact-examples.v1","passed":passed,
        "source_freeze_sha256":args.freeze_sha256,"source_before":before,"source_after":after,
        "cases":rows,"case_count":len(rows),"fatal":fatal,"seconds":time.perf_counter()-began,
        "new_NDU_numeric_inverse_solves":0,"new_reference_inverse_solves":0,
        "square_root_evaluations":0,"transcendental_evaluations":0,"new_model_calls":0,
        "native_owner_hia_calls":0,"fraction_operations_individually_counted":False,
        "full_policy_optimizer_executed":False,"actual_data_or_prices_changed":False,
        "scope":"eight declared exact-rational and two binary64-point-conversion examples",
        "automatic_retry":False}
    body=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with os.fdopen(descriptor,"wb") as stream:
        stream.write(body);stream.flush();os.fsync(stream.fileno())
    print(json.dumps({"passed":passed,"case_count":len(rows),"identity":pin(body),"seconds":report["seconds"],"fatal":fatal},sort_keys=True))
    if not passed: raise SystemExit(1)
if __name__=="__main__": main()
