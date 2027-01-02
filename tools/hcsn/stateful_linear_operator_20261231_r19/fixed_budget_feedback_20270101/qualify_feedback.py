"""Frozen deterministic qualification of fixed-dual HCSN feedback.

The 75-decimal oracle imports no candidate CDF, derivative or cost helper.
This driver checks a finite panel and a deterministic conditional-kernel tower;
it neither samples controlled trajectories nor certifies every reachable state.
"""
import argparse
import copy
import hashlib
import importlib
import json
import math
import platform
from pathlib import Path
import sys
import time
import traceback

import mpmath as mp
import numpy as np
import scipy


def cell(beta=.2, diffusion=.5, coordinate=.6, refractory=1., reset=.7, kind="active", count=0):
    return dict(beta=beta, diffusion=diffusion, coordinate=coordinate, refractory=refractory,
                reset=reset, kind=kind, count=count)


def problem(name, cells=None, **kw):
    cells = cells or [cell()]
    p = dict(id=name, origin_time=0., duration=.75, temperature=.8, terminal_cost=.03,
             cells=cells, hit_costs=[.1]*len(cells), pair_costs=[], resource_weights=[1]*len(cells),
             resource_initial=0, resource_budget=0)
    p.update(kw)
    return p


def state(p, elapsed=0., cells=None):
    return dict(elapsed=elapsed, cells=cells or [dict(kind=c["kind"], coordinate=c["coordinate"],
                added_count=0) for c in p["cells"]])


def panel():
    rows = []
    def add(name, p=None, s=None, dual=1.2):
        p = p or problem(name)
        rows.append(dict(name=name, problem=p, state=s or state(p), dual=dual))
    add("single_binding_field")
    add("zero_dual", dual=0.)
    add("negative_drift_fee", problem("negative_drift_fee", [cell(beta=-.4)], hit_costs=[-.3]), dual=.7)
    add("multiple_events", problem("multiple_events", duration=2.5, resource_budget=1))
    add("refractory_atom", problem("refractory_atom", [cell(kind="refractory", coordinate=.25)]))
    add("refractory_with_future", problem("refractory_with_future", [cell(kind="refractory", coordinate=.5)], duration=1.25))
    p = problem("history65", [cell(count=64)], duration=2.5, resource_budget=2)
    add("history65", p, state(p,.5,[dict(kind="refractory",coordinate=.25,added_count=1)]))
    p = problem("history66", [cell(count=64)], duration=3.5, resource_budget=1)
    add("history66", p, state(p,2.5,[dict(kind="active",coordinate=.4,added_count=2)]))
    add("already_overflow", problem("already_overflow", resource_initial=2, resource_budget=1))
    p = problem("terminal_safe")
    add("terminal_safe", p, state(p,.75,[dict(kind="active",coordinate=.8,added_count=0)]))
    p = problem("terminal_overflow")
    add("terminal_overflow", p, state(p,.75,[dict(kind="refractory",coordinate=.25,added_count=1)]))
    add("structural_safe", problem("structural_safe", resource_budget=20))
    add("zero_resource", problem("zero_resource", resource_weights=[0]))
    add("two_independent", problem("two_independent",[cell(),cell(beta=-.1,diffusion=.7,coordinate=.9)]))
    add("two_coupled", problem("two_coupled",[cell(count=1),cell(count=2,coordinate=.8)],
        pair_costs=[[0,1,-.07]],resource_weights=[1,2],resource_budget=1))
    add("two_phases", problem("two_phases",[cell(),cell(kind="refractory",coordinate=.5)]))
    cs = [cell(beta=.1*i,coordinate=.4+.15*i,refractory=.75) for i in range(4)]
    add("four_chain",problem("four_chain",cs,duration=1.25,pair_costs=[[0,1,.03],[1,2,-.04],[2,3,.05]],resource_budget=2))
    add("four_cycle_zero_weight",problem("four_cycle_zero_weight",cs,duration=1.25,
        pair_costs=[[0,1,.03],[0,3,-.04],[1,2,.05],[2,3,.02]],resource_weights=[1,0,2,1],resource_budget=2))
    cs = [cell(coordinate=.5+.1*i,refractory=1.25,count=i) for i in range(4)]
    add("four_complete_graph",problem("four_complete_graph",cs,temperature=1.3,
        pair_costs=[[i,j,.015*(-1 if (i+j)%2 else 1)] for i in range(4) for j in range(i+1,4)],resource_budget=2))
    p=problem("split_large_origin",[cell(refractory=1.5)],origin_time=float(2**53),duration=3.)
    add("split_large_origin",p,state(p,.5,[dict(kind="active",coordinate=.4,added_count=0)]))
    p=problem("terminal_large_dual_small_fee",[cell(beta=.5,coordinate=1.,reset=1.)],duration=.5,
        temperature=1e200,terminal_cost=1e-12,hit_costs=[0.])
    add("terminal_large_dual_small_fee",p,state(p,.5,[dict(kind="refractory",coordinate=.25,added_count=1)]),1e200)
    cs=[cell(beta=-.12416409522578564,diffusion=.790491443655758,coordinate=.4806918106986774,refractory=2.,reset=1.),
        cell(beta=-.24459879980050786,diffusion=.575264727202023,coordinate=1.407136582102105,refractory=2.,reset=1.)]
    add("near_one_positive_feasible_tail",problem("near_one_positive_feasible_tail",cs,temperature=1.,terminal_cost=0.,
        hit_costs=[-21.80761052451947,-24.34532473787339]),dual=2.546452542387348)
    cs=[cell(beta=0.,coordinate=1.,reset=1.),cell(beta=0.,kind="refractory",coordinate=0.,reset=1.,count=1)]
    add("exact_fee_dual_cancellation",problem("exact_fee_dual_cancellation",cs,duration=.5,temperature=1.,terminal_cost=0.,
        hit_costs=[-1.,0.],pair_costs=[[0,1,1e-20]],resource_weights=[1,0]),dual=1.)
    for label,scale in (("large",1e200),("small",1e-200)):
        add("temperature_scale_"+label,problem("temperature_scale_"+label,[cell(beta=0.,coordinate=1.,reset=1.)],
            duration=.5,temperature=scale,terminal_cost=0.,hit_costs=[scale]),dual=0.)
    return rows


def dump(path, value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Audit:
    def __init__(self):
        self.checks=0; self.max_ratio=0.; self.worst=None
        self.calls=dict(candidate_attempts=0,candidate_successes=0,candidate_errors=0,mp_reference_calls=0,
                        initial_fit_calls=0,initial_fit_successes=0,initial_fit_errors=0,tower_candidate_calls=0)
        self.work={}; self.phase="panel"
    def close(self,label,got,want,atol=3e-10,rtol=5e-9):
        with mp.workdps(75):
            got,want=mp.mpf(got),mp.mpf(want)
            if not mp.isfinite(got) or not mp.isfinite(want): raise AssertionError(label+": nonfinite")
            error=abs(got-want); allowed=mp.mpf(atol)+mp.mpf(rtol)*abs(want)
            ratio=error/allowed if allowed else (mp.inf if error else 0)
            self.checks+=1
            if ratio>self.max_ratio:
                self.max_ratio=float(ratio); self.worst=dict(label=label,error=mp.nstr(error,20),allowed=mp.nstr(allowed,20))
            if error>allowed: raise AssertionError(f"{label}: got {mp.nstr(got,22)}, expected {mp.nstr(want,22)}")
    def exact(self,label,got,want):
        self.checks+=1
        if got!=want: raise AssertionError(f"{label}: {got!r} != {want!r}")
    def attach(self,candidate):
        original=candidate.evaluate_fixed_feedback
        def observed(*args,**kw):
            self.calls["candidate_attempts"]+=1
            if self.phase=="tower": self.calls["tower_candidate_calls"]+=1
            try: result=original(*args,**kw)
            except Exception:
                self.calls["candidate_errors"]+=1; raise
            self.calls["candidate_successes"]+=1
            for k,v in result["counters"].items(): self.work[k]=self.work.get(k,0)+v
            return result
        candidate.evaluate_fixed_feedback=observed
        original_fit=candidate.solve_initial_budget
        def observed_fit(*args,**kw):
            self.calls["initial_fit_calls"]+=1
            try: result=original_fit(*args,**kw)
            except Exception:
                self.calls["initial_fit_errors"]+=1; raise
            self.calls["initial_fit_successes"]+=1
            return result
        candidate.solve_initial_budget=observed_fit
    def compare(self,name,result,expected):
        for key in ("h","log_h","conditional_risk","conditional_feasible","penalized_value","original_policy_value","h_horizon_over_h"):
            self.close(name+"/"+key,result[key],expected[key])
        self.exact(name+"/probability_range",0<=result["conditional_risk"]<=1,True)
        self.exact(name+"/joint_length",len(result["joint"]),len(expected["joint"]))
        for j,(a,b) in enumerate(zip(result["joint"],expected["joint"])):
            for key in ("counts","overflow"): self.exact(f"{name}/joint{j}/{key}",a[key],b[key])
            for key in ("passive","controlled","cost"): self.close(f"{name}/joint{j}/{key}",a[key],b[key],2e-12,2e-9)
        for i,(a,b) in enumerate(zip(result["cells"],expected["cells"])):
            for key,want in b.items():
                if want is None: self.exact(f"{name}/cell{i}/{key}",a[key],None)
                else: self.close(f"{name}/cell{i}/{key}",a[key],want)
        for key in ("linear_residual_ratio","risk_martingale_residual"):
            self.close(name+"/"+key,result[key],0,5e-9,0)
        self.close(name+"/scaled_hjb_residual",result["hjb_residual"]/result["temperature"],0,5e-9,0)
        for key in ("time_steps","sampled_paths","dual_reoptimizations","owner_writes"):
            self.exact(name+"/"+key,result["counters"][key],0)


def rejection_panel(f,a):
    records=[]
    def reject(group,label,callback):
        try: callback()
        except (ValueError,ArithmeticError,TypeError) as exc:
            records.append(dict(group=group,label=label,exception=type(exc).__name__,message=str(exc)))
        else: raise AssertionError("rejection unexpectedly accepted: "+label)
    p=problem("reject"); s=state(p)
    def call(pp=None,ss=None,d=1.2,**kw): return f.evaluate_fixed_feedback(pp or p,ss or s,d,**kw)
    bad=copy.deepcopy(p); bad.pop("resource_budget")
    reject("shape","missing_field",lambda:call(bad))
    reject("scalar","bool_dual",lambda:call(d=True))
    reject("scalar","nan_dual",lambda:call(d=float("nan")))
    reject("dual","negative_dual",lambda:call(d=-1.))
    bad=dict(p,temperature=0.)
    reject("temperature","zero_temperature",lambda:call(bad))
    for elapsed in (-.1,1.): reject("elapsed","elapsed_"+str(elapsed),lambda e=elapsed:call(ss=dict(s,elapsed=e)))
    bad=dict(p,duration=1.)
    reject("time_precision","nonrepresentable_remaining",lambda:call(bad,dict(s,elapsed=.1)))
    bad=copy.deepcopy(s); bad["cells"][0]["coordinate"]+=.1
    reject("initial_state","changed_at_zero",lambda:call(ss=bad))
    for count in (True,2):
        bad=copy.deepcopy(s); bad["cells"][0]["added_count"]=count
        reject("history","invalid_increment_"+str(count),lambda b=bad:call(ss=b))
    bad=state(p,.25,[dict(kind="refractory",coordinate=.4,added_count=1)])
    reject("phase","future_hit_time",lambda:call(ss=bad))
    rp=problem("early_release",[cell(kind="refractory",coordinate=.2)])
    rs=state(rp,.25,[dict(kind="active",coordinate=.6,added_count=1)])
    reject("refractory_clock","event_before_initial_release",lambda:call(rp,rs))
    reject("work_budget","joint_budget_one",lambda:call(max_joint_states=1))
    reject("cost_span","cost_span_limit",lambda:call(dict(p,hit_costs=[1000.])))
    for eps in (0.,1.): reject("initial_fit","epsilon_"+str(eps),lambda e=eps:f.solve_initial_budget(p,e))
    reject("initial_fit","unavoidable_root_overflow",lambda:f.solve_initial_budget(dict(p,resource_initial=1),.08))
    a.exact("rejections/category_count",len({r["group"] for r in records}),13)
    return records


def tower(f,a,ref):
    p=problem("physical_tower",terminal_cost=0.); initial=f.evaluate_fixed_feedback(p,state(p),1.2)
    b,D,x,T,split,lam,kappa,delta=map(mp.mpf,(.2,.5,.6,.75,.25,.8,.1,1.2))
    w=mp.exp(-(kappa+delta)/lam); F=ref.cdf(b,D,x,T); h=1+(w-1)*F
    root_risk=w*F/h; upper=mp.mpf(5)
    tail=mp.erfc((upper-x+b*split)/mp.sqrt(4*D*split))/2*max(mp.mpf(1),w)/h
    reports=[]; a.phase="tower"
    for order in (48,96):
        nodes,weights=np.polynomial.legendre.leggauss(order); masses=[]; risks=[]
        for node,weight in zip(nodes,weights):
            y=upper*(mp.mpf(float(node))+1)/2; jac=upper*mp.mpf(float(weight))/2
            killed=mp.exp(-b*(y-x)/(2*D)-b*b*split/(4*D))/mp.sqrt(4*mp.pi*D*split)*(
                mp.exp(-(y-x)**2/(4*D*split))-mp.exp(-(y+x)**2/(4*D*split)))
            future=1+(w-1)*ref.cdf(b,D,y,T-split); density=killed*future/h
            r=f.evaluate_fixed_feedback(p,state(p,float(split),[dict(kind="active",coordinate=float(y),added_count=0)]),float(delta))
            masses.append(jac*density); risks.append(jac*density*mp.mpf(r["conditional_risk"]))
            tau=split*(mp.mpf(float(node))+1)/2; jac=split*mp.mpf(float(weight))/2
            hit=x/mp.sqrt(4*mp.pi*D*tau**3)*mp.exp(-(x-b*tau)**2/(4*D*tau))
            r=f.evaluate_fixed_feedback(p,state(p,float(split),[dict(kind="refractory",coordinate=float(split-tau),added_count=1)]),float(delta))
            masses.append(jac*w*hit/h); risks.append(jac*w*hit/h*mp.mpf(r["conditional_risk"]))
        mass,risk=mp.fsum(masses),mp.fsum(risks); tolerance=2e-8 if order==48 else 3e-10
        a.close(f"tower{order}/mass",mass,1,tolerance,0)
        a.close(f"tower{order}/risk",risk,root_risk,tolerance,0)
        reports.append(dict(order=order,mass=mp.nstr(mass,30),expected_risk=mp.nstr(risk,30)))
    a.close("tower/root_risk",initial["conditional_risk"],root_risk,2e-12,2e-10)
    a.exact("tower/controlled_tail_bound",tail<mp.mpf("1e-16"),True); a.phase="other"
    return dict(split_time=.25,active_integral_upper=5.,controlled_active_tail_bound=mp.nstr(tail,30),
                root_risk=mp.nstr(root_risk,30),orders=reports,sampled_paths=0)


def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--output",required=True); args=parser.parse_args()
    out=Path(args.output).resolve(); out.mkdir(parents=True,exist_ok=False); started=time.time()
    here=Path(__file__).resolve().parent; root=here if (here/"fixed_budget_feedback.py").exists() else here.parent
    files=[root/n for n in ("fixed_budget_feedback.py","count_potential.py","entropy_control.py","transient_reference.py")]+[here/"independent_reference.py",Path(__file__).resolve()]
    frozen=out/"frozen_src"; frozen.mkdir(); source=[]
    for path in files:
        data=path.read_bytes(); (frozen/path.name).write_bytes(data)
        source.append(dict(name=path.name,sha256=hashlib.sha256(data).hexdigest(),bytes=len(data)))
    freeze=dict(schema="hcsn-fixed-feedback-six-source-v1",files=source); dump(out/"SOURCE_FREEZE.json",freeze)
    sys.path.insert(0,str(frozen)); f=importlib.import_module("fixed_budget_feedback"); ref=importlib.import_module("independent_reference")
    a=Audit(); a.attach(f); cases=panel(); dump(out/"CASES.json",cases); result={"status":"running"}
    try:
        outputs={}
        for row in cases:
            name=row["name"]; got=f.evaluate_fixed_feedback(row["problem"],row["state"],row["dual"])
            a.calls["mp_reference_calls"]+=1; expected=ref.enumerate_reference(row["problem"],row["state"],row["dual"])
            a.compare(name,got,expected); outputs[name]=got; row["result"]=got
            if name=="near_one_positive_feasible_tail":
                a.exact(name+"/not_structural_overflow",got["structural_overflow"],False)
                a.close(name+"/tail",got["conditional_feasible"],expected["conditional_feasible"],1e-35,2e-9)
                for i in range(2): a.close(name+f"/tail_derivative{i}",got["cells"][i]["risk_x"],expected["cells"][i]["risk_x"],1e-33,2e-8)
            if name=="exact_fee_dual_cancellation":
                for key,want in (("log_h",expected["log_h"]),("u",expected["cells"][0]["u_star"])):
                    actual=got["log_h"] if key=="log_h" else got["cells"][0]["u_star"]
                    a.close(name+"/tiny_"+key,actual,want,1e-40,2e-9); a.exact(name+"/nonzero_"+key,actual!=0,True)
            if name=="terminal_large_dual_small_fee": a.exact(name+"/preserved_fee",got["original_policy_value"],1e-12)
            if name.startswith("temperature_scale"):
                a.close(name+"/relative_value",got["original_policy_value"],expected["original_policy_value"],1e-300,2e-9)
        a.exact("history65",outputs["history65"]["cells"][0]["history_count"],65)
        a.exact("history66",outputs["history66"]["cells"][0]["history_count"],66)
        a.exact("split_exact_endpoint",outputs["split_large_origin"]["clock"]["absolute_endpoint_exact"],str(2**53+3))
        a.close("temperature_control_invariance",outputs["temperature_scale_large"]["cells"][0]["u_star"],outputs["temperature_scale_small"]["cells"][0]["u_star"],1e-13,1e-12)
        fits=[]
        for eps in (.08,1e-8,.9):
            p=problem("initial_fit"); fit=f.solve_initial_budget(p,eps)
            a.calls["mp_reference_calls"]+=1; expected=ref.enumerate_reference(p,state(p),fit["dual"])
            a.compare("initial_fit_"+str(eps),fit["result"],expected)
            a.exact("fit/feasible",fit["result"]["conditional_risk"]<=eps+5e-12,True)
            if fit["binding"]: a.close("fit/target",expected["conditional_risk"],eps,5e-12,0)
            else: a.exact("fit/noop",fit["dual"],0.)
            fits.append(dict(epsilon=eps,dual=fit["dual"],binding=fit["binding"],risk=fit["result"]["conditional_risk"]))
        mp.mp.dps=75; tower_result=tower(f,a,ref); a.phase="rejections"; rejected=rejection_panel(f,a)
        for record in source: a.exact("source_unchanged/"+record["name"],sha(frozen/record["name"]),record["sha256"])
        result.update(status="passed",positive_panel_cases=len(cases),fits=fits,tower=tower_result,rejections=rejected)
    except Exception:
        error=traceback.format_exc(); (out/"FAILURE.log").write_text(error); result.update(status="failed",failure=error)
    result.update(schema="hcsn-fixed-feedback-qualification-v1",checks=a.checks,max_normalized_error=a.max_ratio,worst_check=a.worst,
        actual_calls=a.calls,actual_candidate_work=a.work,source_freeze=freeze,elapsed_seconds=time.time()-started,
        environment=dict(python=sys.version,platform=platform.platform(),mpmath=mp.__version__,numpy=np.__version__,scipy=scipy.__version__),
        scope=dict(reference_decimal_digits=75,maximum_cells=4,maximum_joint_rows=4096,sampled_paths=0,owner_writes=0,
            native_hia_executions=0,device_executions=0,claim="finite numerical panel and deterministic one-event tower only"))
    dump(out/"CASES.json",cases); dump(out/"RESULT.json",result)
    print(json.dumps({k:result[k] for k in ("status","checks","actual_calls","elapsed_seconds")},indent=2))
    return 0 if result["status"]=="passed" else 1


if __name__=="__main__":
    raise SystemExit(main())
