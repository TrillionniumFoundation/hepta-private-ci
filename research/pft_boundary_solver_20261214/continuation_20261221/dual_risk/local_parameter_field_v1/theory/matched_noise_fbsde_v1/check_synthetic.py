#!/usr/bin/env python3
"""Frozen deterministic quadrature checks of matched-noise field control.
No model, data sampling, training, package install, or Monte Carlo inference.
"""
import argparse, hashlib, json, math, os, platform, resource, sys, time, traceback
from pathlib import Path
import numpy as np
from scipy.optimize import brentq
from scipy.special import expit, logsumexp, roots_hermitenorm
import scipy

START = time.perf_counter()
CPU0 = time.process_time()
COUNTS = {"quadrature_calls": 0, "quadrature_points": 0, "mode_calls": 0,
          "mode_newton_steps": 0, "loss_vector_calls": 0,
          "brent_function_calls": 0, "model_calls": 0, "new_data_samples": 0,
          "quadrature_calls_started": 0, "quadrature_calls_completed": 0,
          "quadrature_points_started": 0, "quadrature_points_completed": 0}
NONFINITE_VALUES = 0
CHECKS = []
QUAD = {}
A = np.array([[2.0, 0.5], [0.5, 1.6]], dtype=np.float64)
AI = np.linalg.inv(A)
CHOL = np.linalg.cholesky(A)

def deadline():
    if time.perf_counter() - START > 40.0:
        raise RuntimeError("fixed_40_second_internal_deadline")

def plain(v):
    global NONFINITE_VALUES
    if isinstance(v, np.ndarray): return plain(v.tolist())
    if isinstance(v, np.generic): return plain(v.item())
    if isinstance(v, float) and not math.isfinite(v):
        NONFINITE_VALUES += 1
        return {"non_finite": repr(v)}
    if isinstance(v, dict): return {str(k): plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)): return [plain(x) for x in v]
    return v

def check(name, condition, **evidence):
    CHECKS.append({"name": name, "passed": bool(condition), **plain(evidence)})

def close(name, observed, expected, atol, rtol=0.0):
    o, e = np.asarray(observed, dtype=float), np.asarray(expected, dtype=float)
    err = float(np.max(np.abs(o-e)))
    allowance = atol + rtol*float(np.max(np.abs(e)))
    check(name, np.isfinite(o).all() and np.isfinite(e).all() and err <= allowance,
          max_abs_error=err, allowance=allowance, observed=o, expected=e)

class CE:
    kind = "binary_shared_field_cross_entropy"
    Hbar = np.diag([0.25, 0.5])
    floor = 2.0*math.log(2.0)
    counts = np.array([1.0, 2.0])
    positive = np.array([1.0, 1.0])
    offsets = np.array([0.2, -0.3])
    def value(self, y):
        COUNTS["loss_vector_calls"] += 1
        t = np.asarray(y) + self.offsets
        return np.sum(self.counts*np.logaddexp(0.0, t)-self.positive*t, axis=-1)
    def grad(self, y):
        return self.counts*expit(np.asarray(y)+self.offsets)-self.positive
    def hess(self, y):
        p = expit(np.asarray(y)+self.offsets)
        diagonal = self.counts*p*(1.0-p)
        if diagonal.ndim == 1: return np.diag(diagonal)
        result = np.zeros((len(diagonal),2,2))
        result[:,0,0] = diagonal[:,0]
        result[:,1,1] = diagonal[:,1]
        return result
    def remainder(self, a, eta):
        return self.value(a+eta)-float(self.value(a))-eta@self.grad(a)

class Quadratic:
    kind = "quadratic_independent_oracle"
    Q = np.array([[1.2,0.15],[0.15,0.7]])
    target = np.array([0.6,-0.5])
    constant = 0.3
    Hbar = Q
    def value(self,y):
        COUNTS["loss_vector_calls"] += 1
        d = np.asarray(y)-self.target
        return 0.5*np.einsum("...i,ij,...j->...",d,self.Q,d)+self.constant
    def grad(self,y): return (np.asarray(y)-self.target)@self.Q
    def hess(self,y):
        if np.asarray(y).ndim==1: return self.Q
        return np.broadcast_to(self.Q,(len(y),2,2))
    def remainder(self,a,eta):
        return 0.5*np.einsum("...i,ij,...j->...",eta,self.Q,eta)

def grid(order):
    if order not in QUAD:
        q,w = roots_hermitenorm(order)
        ix,iy = np.meshgrid(np.arange(order),np.arange(order),indexing="ij")
        z = np.stack([q[ix.ravel()],q[iy.ravel()]],axis=1)
        log_weights = np.log(w[ix.ravel()])+np.log(w[iy.ravel()])-math.log(2*math.pi)
        QUAD[order]=(z,log_weights)
    return QUAD[order]

def objective(y,x,tau,lam,model):
    d=y-x
    return float(d@AI@d/(2*tau)+lam*model.value(y))

def mode(x,tau,lam,model):
    COUNTS["mode_calls"]+=1
    y=x.copy()
    for step in range(60):
        deadline()
        r=AI@(y-x)/tau+lam*model.grad(y)
        if float(np.max(np.abs(r)))<=2e-12: return y, r, step
        H=AI/tau+lam*model.hess(y)
        direction=np.linalg.solve(H,r)
        before=objective(y,x,tau,lam,model)
        directional=float(r@direction)
        accepted=False
        for backtrack in range(30):
            scale=2.0**(-backtrack)
            candidate=y-scale*direction
            after=objective(candidate,x,tau,lam,model)
            if after<=before-1e-4*scale*directional+2e-15:
                y=candidate
                accepted=True
                break
        if not accepted: raise RuntimeError("mode_line_search_failed")
        COUNTS["mode_newton_steps"]+=1
    raise RuntimeError("mode_iteration_budget_exceeded")

def stats(x,tau,eps,lam,model,order,center=None):
    COUNTS["quadrature_calls_started"]+=1
    deadline()
    if center is None: a,_,iterations=mode(x,tau,lam,model)
    else: a=np.asarray(center,dtype=float).copy();iterations=0
    r=AI@(a-x)/tau+lam*model.grad(a)
    shift=-tau*A@r
    slow=objective(a,x,tau,lam,model)-0.5*tau*float(r@A@r)
    z,log_weights=grid(order)
    COUNTS["quadrature_points_started"]+=len(z)
    eta=shift+math.sqrt(eps*tau)*(z@CHOL.T)
    ys=a+eta
    losses=model.value(ys)
    remainder=model.remainder(a,eta)
    lw=log_weights-lam*remainder/eps
    logmu=float(logsumexp(lw))
    weights=np.exp(lw-logmu)
    ell=float(weights@losses)
    variance=float(weights@((losses-ell)**2))
    grads=model.grad(ys)
    gmean=weights@grads
    gd=grads-gmean
    gcov=(gd*weights[:,None]).T@gd
    hmean=np.einsum("n,nij->ij",weights,model.hess(ys))
    gf=lam*gmean
    hf=lam*hmean-(lam*lam/eps)*gcov
    eig,U=np.linalg.eigh(model.Hbar)
    Q=(U*np.sqrt(np.maximum(eig,0.0)))@U.T
    M=np.eye(2)+lam*tau*Q@A@Q
    sign,logdet=np.linalg.slogdet(M)
    if sign<=0: raise RuntimeError("nonpositive_M")
    v=Q@shift
    logc=-0.5*float(logdet)-lam/(2*eps)*float(v@np.linalg.solve(M,v))
    F=slow-eps*logmu
    log_second=float(logsumexp(log_weights-2.0*lam*remainder/eps))
    ess=math.exp(2.0*logmu-log_second)
    mean_y=weights@ys
    yd=ys-mean_y
    covariance=(yd*weights[:,None]).T@yd
    COUNTS["quadrature_calls"]+=1
    COUNTS["quadrature_points"]+=len(z)
    COUNTS["quadrature_calls_completed"]+=1
    COUNTS["quadrature_points_completed"]+=len(z)
    return plain({"F":F,"ell":ell,"variance":variance,"cost":F-lam*ell,
        "gradient":gf,"hessian":hf,"mode":a,"residual":r,"mode_iterations":iterations,
        "shift":shift,"S_low":slow,"S_at_center":objective(a,x,tau,lam,model),
        "log_mu":logmu,"log_c":logc,"mu":math.exp(logmu),
        "c":math.exp(logc),"ess_fraction":ess,
        "lower_value":slow,"upper_value":slow-eps*logc,
        "min_bregman":float(np.min(remainder)),
        "max_log_weight":float(np.max(-lam*remainder/eps)),
        "mean_y":mean_y,"covariance":covariance,"order":order,
        "x":x,"tau":tau,"epsilon":eps,"lambda":lam})

def direct(x,tau,eps,lam,model,order):
    COUNTS["quadrature_calls_started"]+=1
    deadline()
    z,lw=grid(order)
    COUNTS["quadrature_points_started"]+=len(z)
    ys=x+math.sqrt(eps*tau)*(z@CHOL.T)
    l=model.value(ys)
    terms=lw-lam*l/eps
    lz=float(logsumexp(terms))
    w=np.exp(terms-lz)
    COUNTS["quadrature_calls"]+=1;COUNTS["quadrature_points"]+=len(z)
    COUNTS["quadrature_calls_completed"]+=1
    COUNTS["quadrature_points_completed"]+=len(z)
    return {"F":-eps*lz,"ell":float(w@l)}

def quadratic_oracle(x,tau,eps,lam,model):
    K=AI/tau+lam*model.Q
    mu=np.linalg.solve(K,AI@x/tau+lam*model.Q@model.target)
    cov=eps*np.linalg.inv(K)
    sign,ld=np.linalg.slogdet(np.eye(2)+lam*tau*A@model.Q)
    if sign<=0: raise RuntimeError("quadratic_logdet")
    F=objective(mu,x,tau,lam,model)+0.5*eps*float(ld)
    d=mu-model.target
    ell=model.constant+0.5*float(d@model.Q@d)+0.5*float(np.trace(model.Q@cov))
    var=0.5*float(np.trace((model.Q@cov)@(model.Q@cov)))+float(d@model.Q@cov@model.Q@d)
    prior_cov=eps*tau*A
    kl=0.5*(float(np.trace(np.linalg.solve(prior_cov,cov)))+
            float((mu-x)@np.linalg.solve(prior_cov,mu-x))-2+
            float(np.linalg.slogdet(prior_cov)[1]-np.linalg.slogdet(cov)[1]))
    return plain({"F":F,"ell":ell,"variance":var,"mean_y":mu,"covariance":cov,
                  "epsilon_KL":eps*kl,"cost":F-lam*ell})

def finite_gradient(x,fn,h):
    answer=np.zeros(2)
    for i in range(2):
        delta=np.eye(2)[i]*h
        answer[i]=(fn(x+delta)-fn(x-delta))/(2*h)
    return answer

def finite_hessian(x,fn,h):
    answer=np.zeros((2,2));f0=fn(x)
    for i in range(2):
        di=np.eye(2)[i]*h
        answer[i,i]=(fn(x+di)-2*f0+fn(x-di))/(h*h)
    a=np.array([h,h]);b=np.array([h,-h])
    answer[0,1]=answer[1,0]=(fn(x+a)-fn(x+b)-fn(x-b)+fn(x-a))/(4*h*h)
    return answer

def execute(protocol, results):
    ce=CE();quad=Quadratic()
    x=np.array(protocol["initial_x"],dtype=float)
    tau=float(protocol["tau"]);eps=float(protocol["epsilon"])
    main_order=protocol["main_order"]
    results.update({"ce_grid":[],"quadratic_grid":[],"derivative_cases":[],
                    "zero_noise_cases":[],"shifted_center":None,"dimension_cost":[]})
    close("A_binary_margin_factor",A,2*np.array(protocol["Gamma"]),0)
    for lam in protocol["lambda_grid"]:
        reference=stats(x,tau,eps,lam,ce,main_order)
        low=stats(x,tau,eps,lam,ce,protocol["comparison_order"])
        raw=direct(x,tau,eps,lam,ce,main_order)
        for key in ["F","ell","variance"]:
            close(f"ce_{lam}_quadrature_{key}",reference[key],low[key],2e-9)
        close(f"ce_{lam}_direct_F",reference["F"],raw["F"],2e-8)
        close(f"ce_{lam}_direct_ell",reference["ell"],raw["ell"],2e-8)
        check(f"ce_{lam}_convex_bregman",reference["min_bregman"]>=-2e-12,
              minimum=reference["min_bregman"])
        check(f"ce_{lam}_value_enclosure",
              reference["lower_value"]-2e-11<=reference["F"]<=reference["upper_value"]+2e-11,
              F=reference["F"],lower=reference["lower_value"],upper=reference["upper_value"])
        check(f"ce_{lam}_mu_bounds",reference["c"]-2e-11<=reference["mu"]<=1+2e-11,
              mu=reference["mu"],c=reference["c"])
        check(f"ce_{lam}_population_ESS_numeric",reference["ess_fraction"]+2e-11>=reference["mu"],
              ESS=reference["ess_fraction"],mu=reference["mu"])
        results["ce_grid"].append({"reference":reference,"lower_order":low,"direct":raw})
        q=stats(x,tau,eps,lam,quad,main_order)
        oracle=quadratic_oracle(x,tau,eps,lam,quad)
        for key in ["F","ell","variance","mean_y","covariance"]:
            close(f"quadratic_{lam}_{key}",q[key],oracle[key],3e-10)
        close(f"quadratic_{lam}_entropy_cost",q["cost"],oracle["epsilon_KL"],3e-10)
        results["quadratic_grid"].append({"quadrature":q,"oracle":oracle})
    for lam in protocol["derivative_lambdas"]:
        base=stats(x,tau,eps,lam,ce,main_order)
        h=protocol["difference_step"]
        plus=stats(x,tau,eps,lam+h,ce,main_order)
        minus=stats(x,tau,eps,lam-h,ce,main_order)
        fder=(plus["F"]-minus["F"])/(2*h)
        elder=(plus["ell"]-minus["ell"])/(2*h)
        close(f"lambda_{lam}_F_prime",fder,base["ell"],2e-6)
        close(f"lambda_{lam}_ell_prime",elder,-base["variance"]/eps,2e-6)
        fn=lambda xx:stats(xx,tau,eps,lam,ce,main_order)["F"]
        fg=finite_gradient(x,fn,h)
        fh=finite_hessian(x,fn,h)
        close(f"lambda_{lam}_gradient",fg,base["gradient"],2e-6)
        close(f"lambda_{lam}_hessian",fh,base["hessian"],2e-5)
        ftplus=stats(x,tau+h,eps,lam,ce,main_order)["F"]
        ftminus=stats(x,tau-h,eps,lam,ce,main_order)["F"]
        d_tau=(ftplus-ftminus)/(2*h)
        gf=np.array(base["gradient"]);hf=np.array(base["hessian"])
        rhs=eps*0.5*float(np.trace(A@hf))-0.5*float(gf@A@gf)
        close(f"lambda_{lam}_HJB",d_tau,rhs,2e-6)
        mismatch=eps*0.5*float(np.trace((A+np.diag([0.7,0.4]))@hf))-0.5*float(gf@A@gf)
        check(f"lambda_{lam}_unmatched_diffusion_diagnostic",
              abs(d_tau-mismatch)>1e-5, mismatch_residual=d_tau-mismatch)
        sec_h=0.05
        fp=stats(x,tau,eps,lam+sec_h,ce,main_order)["F"]
        fm=stats(x,tau,eps,lam-sec_h,ce,main_order)["F"]
        lower=(fp-base["F"])/sec_h;upper=(base["F"]-fm)/sec_h
        check(f"lambda_{lam}_secant_expected_loss",
              lower-1e-10<=base["ell"]<=upper+1e-10, lower=lower,ell=base["ell"],upper=upper)
        results["derivative_cases"].append({"lambda":lam,"base":base,"F_derivative":fder,
            "ell_derivative":elder,"finite_gradient":fg,"finite_hessian":fh,
            "HJB_d_tau":d_tau,"HJB_rhs":rhs,"unmatched_residual":d_tau-mismatch,
            "secant_lower":lower,"secant_upper":upper})
    lam=0.6
    canonical=stats(x,tau,eps,lam,ce,main_order)
    offcenter=np.array(canonical["mode"])+np.array([0.35,-0.25])
    shifted=stats(x,tau,eps,lam,ce,main_order,center=offcenter)
    for key in ["F","ell","variance","gradient","hessian"]:
        close("arbitrary_center_corrected_"+key,shifted[key],canonical[key],5e-9)
    COUNTS["quadrature_calls_started"]+=1
    deadline()
    z,lw=grid(main_order)
    COUNTS["quadrature_points_started"]+=len(z)
    eta=math.sqrt(eps*tau)*(z@CHOL.T)
    naive=objective(offcenter,x,tau,lam,ce)-eps*float(logsumexp(lw-lam*ce.remainder(offcenter,eta)/eps))
    COUNTS["quadrature_calls"]+=1
    COUNTS["quadrature_points"]+=len(z)
    COUNTS["quadrature_calls_completed"]+=1
    COUNTS["quadrature_points_completed"]+=len(z)
    check("ignoring_nonzero_mode_residual_changes_value",abs(naive-canonical["F"])>1e-4,
          naive_F=naive,correct_F=canonical["F"],difference=naive-canonical["F"])
    check("arbitrary_center_bound",shifted["lower_value"]<=shifted["F"]+1e-10 and
          shifted["F"]<=shifted["upper_value"]+1e-10, result=shifted)
    results["shifted_center"]={"canonical":canonical,"compensated":shifted,"naive_F":naive}
    baseline=stats(x,tau,eps,0.0,ce,main_order)
    alpha=0.5*(ce.floor+baseline["ell"])
    def root_fn(lam):
        COUNTS["brent_function_calls"]+=1
        return stats(x,tau,eps,lam,ce,main_order)["ell"]-alpha
    lo=root_fn(0.0);hi=root_fn(protocol["root_upper"])
    check("predeclared_root_bracket",lo>0 and hi<0,lower_residual=lo,upper_residual=hi)
    if not (lo>0 and hi<0): raise RuntimeError("predeclared_root_bracket_not_valid")
    root=brentq(root_fn,0.0,protocol["root_upper"],xtol=1e-11,rtol=1e-13,maxiter=80)
    solved=stats(x,tau,eps,root,ce,main_order)
    close("stochastic_expected_boundary",solved["ell"],alpha,1e-9)
    check("stochastic_expected_boundary_positive_cost",solved["cost"]>=0,cost=solved["cost"])
    candidate_duals=[]
    for offset in [-0.3,-0.1,0.1,0.3]:
        ll=max(0.0,root+offset)
        other=stats(x,tau,eps,ll,ce,main_order)
        dual=other["F"]-ll*alpha
        candidate_duals.append({"lambda":ll,"dual":dual})
        check(f"dual_root_dominates_{offset}",solved["cost"]+1e-9>=dual,
              root_cost=solved["cost"],dual=dual)
    results["boundary"]={"alpha":alpha,"loss_floor":ce.floor,"reference_loss":baseline["ell"],
                         "root":root,"solution":solved,"nearby_duals":candidate_duals}
    previous_gap=None
    for ee in protocol["epsilon_grid"]:
        a=stats(x,tau,ee,0.6,ce,main_order)
        gap=a["F"]-a["S_at_center"]
        bound=a["upper_value"]-a["S_at_center"]
        check(f"zero_noise_{ee}_linear_enclosure",-2e-10<=gap<=bound+2e-10,
              gap=gap,bound=bound,gap_over_epsilon=gap/ee)
        if previous_gap is not None:
            check(f"zero_noise_{ee}_observed_decreasing_gap",gap<=previous_gap+2e-9,
                  current=gap,previous=previous_gap)
        previous_gap=gap
        results["zero_noise_cases"].append({"epsilon":ee,"result":a,"gap":gap,"bound":bound})
    delta=0.05;nu=0.01
    for dim in protocol["dimension_grid"]:
        logc=-dim/2*math.log1p(3.0*tau*2.0*0.25)
        logn=math.log(2*math.log(2/delta))-2*logc-2*math.log(math.expm1(nu/eps))
        results["dimension_cost"].append({"dimension":dim,"log_acceptance_lower_bound":logc,
            "log10_sufficient_N":logn/math.log(10),"lambda":3.0,"epsilon":eps,
            "nu":nu,"delta":delta,"bound_is_worst_case":True})
    for left,right in zip(results["dimension_cost"],results["dimension_cost"][1:]):
        check(f"dimension_cost_{right['dimension']}_grows",
              right["log10_sufficient_N"]>left["log10_sufficient_N"],left=left,right=right)
    check("no_model_or_data_samples",COUNTS["model_calls"]==0 and COUNTS["new_data_samples"]==0)
    check("completed_quadrature_accounting",
          COUNTS["quadrature_calls_started"]==COUNTS["quadrature_calls_completed"]==COUNTS["quadrature_calls"] and
          COUNTS["quadrature_points_started"]==COUNTS["quadrature_points_completed"]==COUNTS["quadrature_points"],
          counts=COUNTS.copy())
    deadline()
    return plain(results)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    out=Path(args.output)
    out.mkdir(parents=True,exist_ok=False)
    here=Path(__file__).resolve().parent
    manifest_path=here/"SOURCE_MANIFEST.json"
    manifest_bytes=manifest_path.read_bytes()
    manifest=json.loads(manifest_bytes)
    source_initial={}
    for name,info in manifest["files"].items():
        raw=(here/name).read_bytes()
        digest=hashlib.sha256(raw).hexdigest()
        if digest!=info["sha256"] or len(raw)!=info["bytes"]:
            raise RuntimeError("source_manifest_mismatch:"+name)
        source_initial[name]={"sha256":digest,"bytes":len(raw)}
    protocol=json.loads((here/"PROTOCOL.json").read_text())
    results={"schema":"pft.matched-noise-fbsde.synthetic.v1",
        "scope":"two dimensional fixed deterministic Gaussian quadrature; no model or MC confidence claim",
        "source_manifest_sha256":hashlib.sha256(manifest_bytes).hexdigest(),
        "source_files":source_initial,"protocol":protocol,"completed":False,"errors":[],
        "observations":{}}
    try:
        execute(protocol,results["observations"])
        results["completed"]=True
    except Exception as exc:
        results["errors"].append({"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
    results["checks"]=CHECKS
    results["checks_count"]=len(CHECKS)
    results["checks_passed"]=sum(x["passed"] for x in CHECKS)
    results["all_checks_passed"]=results["completed"] and all(x["passed"] for x in CHECKS)
    results["counts"]=COUNTS
    results["source_after_unchanged"]=all(hashlib.sha256((here/n).read_bytes()).hexdigest()==v["sha256"]
                                         for n,v in source_initial.items())
    results["manifest_after_unchanged"]=manifest_path.read_bytes()==manifest_bytes
    results["all_checks_passed"] &= results["source_after_unchanged"] and results["manifest_after_unchanged"]
    results["wall_seconds"]=time.perf_counter()-START
    results["cpu_seconds"]=time.process_time()-CPU0
    results["max_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    results["environment"]={"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,
        "platform":platform.platform(),"pid":os.getpid(),
        "thread_environment":{k:os.environ.get(k) for k in ["OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"]}}
    results=plain(results)
    results["nonfinite_values_encountered"]=NONFINITE_VALUES
    if NONFINITE_VALUES:
        results["all_checks_passed"]=False
        results["errors"].append({"type":"NonFiniteEvidence","message":"non-finite numbers retained as explicit markers"})
    payload=(json.dumps(results,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    path=out/"RESULTS.json"
    with path.open("xb") as f:
        f.write(payload);f.flush();os.fsync(f.fileno())
    print(json.dumps({"completed":results["completed"],"all_checks_passed":results["all_checks_passed"],
        "checks_passed":results["checks_passed"],"checks_count":results["checks_count"],
        "counts":COUNTS,"wall_seconds":results["wall_seconds"],"cpu_seconds":results["cpu_seconds"],
        "result_sha256":hashlib.sha256(payload).hexdigest(),"result_bytes":len(payload)},sort_keys=True))
if __name__=="__main__":
    main()
