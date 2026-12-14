#!/usr/bin/env python3
"""Independent value-only high-precision checks of prospective law derivatives."""
import argparse,hashlib,json,platform,time
from decimal import Decimal as D,localcontext
from pathlib import Path
import law_gradient_reference as ref

def close(a,b,tol=D("1e-30")):
    error=abs(a-b)
    if error>tol: raise AssertionError("derivative mismatch "+str(error))
    return error

def serial(x):
    if isinstance(x,D): return str(x)
    if isinstance(x,dict): return {k:serial(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)): return [serial(v) for v in x]
    return x

def main(output):
    started=time.perf_counter(); checks=[]; zero=[]; h=D("1e-18")
    with localcontext() as ctx:
        ctx.prec=90
        configs=[(["-.2",".4"],["-.4",".8"],"0"),
                 (["-.2",".4"],["-.4",".8"],"4"),
                 (["-.7",".1","1.2"],["-2",".3","1.1"],"1"),
                 (["-.7",".1","1.2"],["-2",".3","1.1"],"1e-8")]
        for z0,u0,eta0 in configs:
            z,u=list(map(D,z0)),list(map(D,u0)); eta=D(eta0); r=ref.derivatives(z,u,eta)
            close(r["value"],ref.value(z,u,eta),D("1e-75"))
            close(sum(r["logits"]),D(0),D("1e-70")); close(sum(r["utility"]),D(1),D("1e-80"))
            if r["eta"]>D("1e-75"): raise AssertionError("eta monotonicity")
            close(r["eta_identity_error"],D(0),D("1e-65"))
            for coordinate in ("logits","utility"):
                for index in range(len(z)):
                    zp,zm=z.copy(),z.copy(); up,um=u.copy(),u.copy()
                    if coordinate=="logits": zp[index]+=h; zm[index]-=h
                    else: up[index]+=h; um[index]-=h
                    fd=(ref.value(zp,up,eta)-ref.value(zm,um,eta))/(2*h)
                    error=close(fd,r[coordinate][index])
                    checks.append(dict(config=[z0,u0,eta0],coordinate=coordinate,index=index,
                        derivative=r[coordinate][index],finite_difference=fd,error=error))
            if eta:
                fd=(ref.value(z,u,eta+h)-ref.value(z,u,eta-h))/(2*h)
                checks.append(dict(config=[z0,u0,eta0],coordinate="eta",derivative=r["eta"],
                    finite_difference=fd,error=close(fd,r["eta"])))
            else:
                fd=(ref.value(z,u,h)-ref.value(z,u,0))/h
                zero.append(dict(one_sided_eta_fd=fd,derivative=r["eta"],error=close(fd,r["eta"],D("1e-16"))))
            translated=ref.derivatives([x+D("7.3") for x in z],[x+D("2.4") for x in u],eta)
            for key in ("logits","utility"):
                for a,b in zip(translated[key],r[key]): close(a,b,D("1e-65"))
            close(translated["eta"],r["eta"],D("1e-60"))
        lim=ref.derivatives(["-.7",".1","1.2"],["-2",".3","1.1"],"1e-24")
        neutral=ref.derivatives(["-.7",".1","1.2"],["-2",".3","1.1"],"0")
        limit_logit=max(abs(a-b) for a,b in zip(lim["logits"],neutral["logits"]))
        limit_eta=abs(lim["eta"]-neutral["eta"])
        assert limit_logit<D("1e-22") and limit_eta<D("1e-22")
        shared=[]
        for theta in (D(0),D(".1")):
            v,g=ref.two_level(theta); close(v,ref.two_level_value(theta),D("1e-75"))
            fd=(ref.two_level_value(theta+h)-ref.two_level_value(theta-h))/(2*h)
            shared.append(dict(theta=theta,value=v,derivative=g,finite_difference=fd,error=close(g,fd)))
        observations=[]
        for eta in (D(0),D(4)):
            for theta in (-h,D(0),h):
                nested,joint=ref.observation_value(theta,eta)
                close(nested,joint,D("1e-75"))
            full=(ref.observation_value(h,eta)[0]-ref.observation_value(-h,eta)[0])/(2*h)
            joint=(ref.observation_value(h,eta)[1]-ref.observation_value(-h,eta)[1])/(2*h)
            wrong=(ref.observation_value(h,eta,True)[0]-ref.observation_value(-h,eta,True)[0])/(2*h)
            close(full,joint)
            close(wrong/full,D(16)/15)
            if eta==0:
                close(full,-D(3)/32); close(wrong,-D(1)/10)
            observations.append(dict(eta=eta,bayes_coupled_derivative=full,joint_derivative=joint,
                frozen_observation_marginal_derivative=wrong,incorrect_to_correct_ratio=wrong/full))
        actor=ref.derivatives([0,0],[0,1],4)
        outside=D(1)/4; inside=actor["logits"][1]
        assert inside>0 and inside<outside
        deterministic=ref.derivatives([0],[D(".2")],4)
        assert deterministic["utility"]==[D(1)] and deterministic["logits"]==[D(0)] and deterministic["eta"]==0
        invalid=0
        for z,u,e in (([],[],0),([0],[0,1],1),([0],[1],-1),(["NaN"],[1],1)):
            try: ref.derivatives(z,u,e)
            except ValueError: invalid+=1
            else: raise AssertionError("invalid input accepted")
        result=dict(schema="law-gradient-prospective-witness-v1",complete=True,
            python=platform.python_version(),decimal_precision=90,central_step=h,
            coordinate_checks=checks,eta_zero_one_sided=zero,
            eta_zero_limit=dict(eta="1e-24",max_logit_difference=limit_logit,eta_derivative_difference=limit_eta),
            shared_two_level=shared,observation_law_counterexample=observations,
            action_semantics=dict(outside_value=D(".5"),inside_value=actor["value"],
                outside_current_action_logit_gradient=outside,inside_current_action_logit_gradient=inside,
                eta_derivative=actor["eta"],true_belief_not_trained=True),
            deterministic_payoff_chain=deterministic,invalid_cases=invalid,
            max_central_error=max([r["error"] for r in checks]+[r["error"] for r in shared]),
            elapsed_seconds=time.perf_counter()-started,
            scope="Finite analytic/prospective reference only; no actual generator-law update or new heldout data.")
    stage=Path(__file__).parent
    result["sources"]={name:hashlib.sha256((stage/name).read_bytes()).hexdigest()
        for name in ("law_gradient_reference.py","verify_law_gradient.py")}
    Path(output).write_text(json.dumps(serial(result),indent=2)+"\n")
    print(json.dumps({"complete":True,"coordinate_checks":len(checks),
        "shared_checks":len(shared),"max_central_error":str(result["max_central_error"]),
        "elapsed_seconds":result["elapsed_seconds"]}))

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--output",required=True)
    main(p.parse_args().output)
