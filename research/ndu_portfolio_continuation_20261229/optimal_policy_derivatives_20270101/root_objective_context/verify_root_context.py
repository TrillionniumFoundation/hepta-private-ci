"""Declared exact context examples; no numeric root solver or model execution."""
from fractions import Fraction as F
from pathlib import Path
import argparse,hashlib,json,os,signal,time
NAMES=("original_nonmonotone_plan","context_update_root_value_preserved",
       "changed_planning_fee_requires_larger_interface","full_context_jvp")
class Deadline(BaseException): pass
def pin(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def serial(x):
    if type(x) is F:return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
    if isinstance(x,dict):return {k:serial(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [serial(v) for v in x]
    return x
def cases(rows,work):
    def keep(name,ok,data):
        if not ok:raise AssertionError(name)
        rows.append({"name":name,"passed":True,**serial(data)})
    def linear_value(rhs,denominator=F(2)):
        work["closed_form_value_attempts"]+=1
        assert denominator>0
        u=rhs/denominator
        work["closed_form_values_completed"]+=1
        return u
    left=F(-8,3); beta=F(3)
    def parent(u,s):
        mean=(left+u)/2; variance=(u-left)**2/4
        work["exact_square_witness_checks"]+=1
        assert s>0 and s*s==1+variance
        return linear_value(mean-beta*(s-1))
    terminal={"negative":F(-16,3),"zero":F(0)}
    witnesses={"negative":F(1),"zero":F(5,3)}
    child={k:linear_value(w) for k,w in terminal.items()}
    roots={k:parent(child[k],witnesses[k]) for k in terminal}
    keep(NAMES[0],roots=={"negative":F(-4,3),"zero":F(-5,3)},
         {"terminal_menu":terminal,"child_values":child,"root_values":roots,
          "exact_positive_sqrt_witnesses":witnesses,"root_gap":F(1,3),
          "h":1,"rho":1,"lambda":0,"beta":3,"declared_stage_costs":0})
    def psi_right(u,s):return parent(u,s)
    def psi_terminal(w,s):return psi_right(linear_value(w),s)
    replanned={k:psi_terminal(w,witnesses[k]) for k,w in terminal.items()}
    selected=max(replanned,key=replanned.get)
    local=max(child,key=child.get)
    keep(NAMES[1],replanned==roots and selected=="negative" and local=="zero"
         and replanned[selected]==F(-4,3),
         {"context_composition_values":replanned,"root_context_choice":selected,
          "local_scalar_choice":local,"preserved_root_value":replanned[selected],
          "local_scalar_replanning_root_value":replanned[local],
          "unconditional_local_time_consistency_claimed":False})
    same_u=F(-1,2); fees=(F(0),F(1,8))
    fee_values=[linear_value(same_u-fee) for fee in fees]
    keep(NAMES[2],fee_values==[F(-1,4),F(-5,16)] and fee_values[0]!=fee_values[1],
         {"same_child_value":same_u,"declared_candidate_planning_fees":fees,
          "root_values":fee_values,"one_scalar_interface_sufficient":False,
          "sufficient_vector_interface":["child_value","affected_planning_fee"],
          "this_is_a_separate_declared_failure_example_not_a_price_change":True})
    h,rho,c,p,u,v=F(1),F(1,2),F(1,8),F(1,4),F(-1,2),F(-3,4)
    dh,drho,dc,dp,du,dv=F(1,8),F(1,16),F(1,20),F(1,10),F(1,4),F(1,5)
    mean=p*u+(1-p)*v; denominator=1+h*rho
    root=linear_value(mean-h*c,denominator)
    dmean=dp*(u-v)+p*du+(1-p)*dv
    dhc=c*dh+h*dc; dd=rho*dh+h*drho
    full=(dmean-dhc-root*dd)/denominator
    local_only=p*du/denominator; context=full-local_only
    dq=(dp*h-p*dh)/(h*h)
    feasible=[]
    for t in (F(-1,16),F(1,16)):
        ht,rt,ct,pt,ut,vt=(x+t*dx for x,dx in
            ((h,dh),(rho,drho),(c,dc),(p,dp),(u,du),(v,dv)))
        qt=pt/ht
        feasible.append(ht>0 and rt>=0 and ct>=0 and 0<pt<1
                        and ut<0 and vt<0 and ht*qt==pt)
    keep(NAMES[3],root==F(-13,24) and full==F(23,144) and local_only==F(1,24)
         and context==F(17,144) and dq==F(11,160) and dh*(p/h)+h*dq==dp
         and all(feasible),
         {"point_root_value":root,"full_jvp":full,"frozen_context_jvp":local_only,
          "omitted_context_jvp":context,"dmean":dmean,"d_hc":dhc,"d_denominator":dd,
          "q":p/h,"dq":dq,"dp":dp,"two_sided_feasible_radius":F(1,16),
          "fixed_total_physical_horizon_claimed":False})

def main():
    began=time.perf_counter()
    ap=argparse.ArgumentParser()
    ap.add_argument("--freeze-sha256",required=True);ap.add_argument("--output",required=True)
    a=ap.parse_args();here=Path(__file__).resolve().parent
    if not __debug__:raise ValueError("assertions required")
    fraw=(here/"SOURCE_FREEZE.json").read_bytes();freeze=json.loads(fraw)
    if pin(fraw)["sha256"]!=a.freeze_sha256:raise ValueError("external freeze pin")
    names={"ROOT_OBJECTIVE_CONTEXT_REPLANNING_ZH.md","verify_root_context.py"}
    if freeze["schema"]!="hepta.root-objective-context.exact-source.v1" or set(freeze["files"])!=names:
        raise ValueError("closed source")
    before={n:pin((here/n).read_bytes()) for n in names}
    if before!=freeze["files"]:raise ValueError("source identity")
    if hasattr(os,"sched_getaffinity"):
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    fd=os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    rows=[];fatal=None
    work={"closed_form_value_attempts":0,"closed_form_values_completed":0,
          "exact_square_witness_checks":0}
    def deadline(signum,frame):raise Deadline("fixed five-second algebra limit")
    signal.signal(signal.SIGALRM,deadline);signal.alarm(5)
    try:cases(rows,work)
    except BaseException as error:fatal={"type":type(error).__name__,"message":str(error)}
    finally:signal.alarm(0)
    after={n:pin((here/n).read_bytes()) for n in names}
    expected={"closed_form_value_attempts":11,"closed_form_values_completed":11,
              "exact_square_witness_checks":4}
    passed=fatal is None and tuple(x["name"] for x in rows)==NAMES and before==after and work==expected
    r={"schema":"hepta.root-objective-context.exact-examples.v1","passed":passed,
       "source_freeze_sha256":a.freeze_sha256,"source_before":before,"source_after":after,
       "cases":rows,"work":work,"predeclared_work":expected,"fatal":fatal,
       "seconds":time.perf_counter()-began,"automatic_retry":False,
       "new_iterative_or_interval_NDU_solves":0,"square_root_evaluations":0,
       "new_model_calls":0,"native_owner_hia_calls":0,"old_eight_cases_reexecuted":False,
       "production_replanner_executed":False,"actual_prices_or_data_changed":False,
       "scope":"four declared rational examples; eleven exact closed-form node values"}
    body=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with os.fdopen(fd,"wb") as f:f.write(body);f.flush();os.fsync(f.fileno())
    print(json.dumps({"passed":passed,"cases":len(rows),"work":work,"identity":pin(body),
                      "seconds":r["seconds"],"fatal":fatal},sort_keys=True))
    if not passed:raise SystemExit(1)
if __name__=="__main__":main()
