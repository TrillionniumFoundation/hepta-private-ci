#!/usr/bin/env python3
"""One bounded synthetic check of the frozen shared-kernel field derivation."""
import argparse, hashlib, json, math, os, pathlib, resource, sys, time, traceback
import numpy as np
import scipy
from scipy.optimize import brentq, minimize
from scipy.special import logsumexp

COUNTS={"fixed_lambda_solves":0,"newton_iterations":0,"newton_objective_evaluations":0,
        "cross_entropy_evaluations":0}
CHECKS=[]
DEADLINE=0.0

def tick(key=None):
    if key is not None:
        COUNTS[key]+=1
    if time.monotonic()>DEADLINE:
        raise RuntimeError("frozen 20-second compute budget exhausted")
    caps={"fixed_lambda_solves":400,"newton_iterations":20000,
          "newton_objective_evaluations":100000,"cross_entropy_evaluations":200000}
    if any(COUNTS[k]>v for k,v in caps.items()):
        raise RuntimeError("frozen operation budget exhausted")

def check(name, predicate, observed=None, threshold=None):
    row={"name":name,"passed":bool(predicate)}
    if observed is not None: row["observed"]=observed
    if threshold is not None: row["threshold"]=threshold
    CHECKS.append(row)

def softmax(x):
    return np.exp(x-logsumexp(x,axis=-1,keepdims=True))

def entropy(p):
    pos=p>0
    return float(-np.sum(p[pos]*np.log(p[pos])))

def kl(p,q):
    pos=p>0
    return float(np.sum(p[pos]*(np.log(p[pos])-np.log(q[pos]))))

def loss_grad(z,n,v):
    tick("cross_entropy_evaluations")
    x=z+v
    N=n.sum(axis=1)
    loss=float(np.sum(N*logsumexp(x,axis=1)-np.sum(n*x,axis=1)))
    p=softmax(x)
    return loss,N[:,None]*p-n,p

def energy(inv,v):
    return float(.5*np.sum(v*(inv@v)))

def hessian(inv,p,N,lam):
    n,m=p.shape
    out=np.kron(inv,np.eye(m))
    for i in range(n):
        sl=slice(i*m,(i+1)*m)
        out[sl,sl]+=lam*N[i]*(np.diag(p[i])-np.outer(p[i],p[i]))
    return out

def solve_fixed(G,z,n,lam):
    tick("fixed_lambda_solves")
    B=np.linalg.cholesky(G)
    rows,m=z.shape
    T=np.kron(B,np.eye(m))
    U=np.zeros_like(z)
    N=n.sum(axis=1)
    def obj(u):
        tick("newton_objective_evaluations")
        ll,_,_=loss_grad(z,n,B@u)
        return float(.5*np.sum(u*u)+lam*ll)
    for _ in range(60):
        tick("newton_iterations")
        V=B@U
        ll,g,p=loss_grad(z,n,V)
        gu=U+lam*(B.T@g)
        gn=float(np.max(np.abs(gu)))
        if gn<=2e-10:
            return V,{"iterations":_,"white_gradient_max":gn,
                      "objective":float(.5*np.sum(U*U)+lam*ll)}
        C=np.zeros((rows*m,rows*m))
        for i in range(rows):
            sl=slice(i*m,(i+1)*m)
            C[sl,sl]=N[i]*(np.diag(p[i])-np.outer(p[i],p[i]))
        H=np.eye(rows*m)+lam*T.T@C@T
        step=np.linalg.solve(H,gu.ravel()).reshape(U.shape)
        descent=float(np.sum(gu*step))
        f0=obj(U)
        scale=1.0
        for backtrack in range(40):
            cand=U-scale*step
            fc=obj(cand)
            if fc<=f0-1e-4*scale*descent+2e-14*max(1.0,abs(f0)):
                U=cand
                break
            scale*=.5
        else:
            raise RuntimeError("Newton line search exhausted")
    raise RuntimeError("Newton iteration cap exhausted")

def constrained(G,z,n,alpha):
    lo=0.0
    hi=1.0
    for _ in range(32):
        v,_info=solve_fixed(G,z,n,hi)
        if loss_grad(z,n,v)[0]<=alpha: break
        hi*=2
    else: raise RuntimeError("lambda bracket cap exhausted")
    def root(lam):
        v,_=solve_fixed(G,z,n,float(lam))
        return loss_grad(z,n,v)[0]-alpha
    lam=float(brentq(root,lo,hi,xtol=2e-12,rtol=2e-12,maxiter=60))
    v,info=solve_fixed(G,z,n,lam)
    return lam,v,info

def dual(G,z,n,P,lam,alpha):
    N=n.sum(axis=1)
    R=N[:,None]*P-n
    ent=sum(N[i]*entropy(P[i]) for i in range(len(N)))
    d=lam*(float(np.sum(R*z))+ent-alpha)-.5*lam*lam*float(np.sum(R*(G@R)))
    return float(d),R

def rbf(x,y,sigma):
    return np.exp(-np.sum((x[:,None,:]-y[None,:,:])**2,axis=2)/(2*sigma*sigma))

def fixtures():
    return [
      {"name":"four_onehot","h":np.array([[1.,0.,.2],[.2,1.,.1],[-.7,.2,1.],[.4,-.5,.8]]),
       "z":np.array([[.8,-.4,.2,-.7,.1],[-.2,.6,-.5,.1,.3],[.1,-.6,.5,.9,-.3],[.7,.2,-.4,-.2,.8]]),
       "counts":np.eye(5)[[1,2,4,0]],"sigma":.85,"fraction":.45},
      {"name":"near_representations","h":np.array([[1.,.2,0.],[.7,.5,.3],[-.2,.4,1.]]),
       "z":np.array([[1.,-.7,.3,-.2],[.5,.2,-.4,.1],[-.2,.6,.3,-.8]]),
       "counts":np.eye(4)[[1,2,3]],"sigma":.65,"fraction":.50},
      {"name":"positive_merged_counts","h":np.array([[1.,0.,.4],[.1,1.,-.2],[-.5,.3,1.]]),
       "z":np.array([[1.,-1.,.2],[-.4,.8,.1],[.3,-.2,.9]]),
       "counts":np.array([[2.,1.,1.],[1.,3.,1.],[2.,2.,1.]]),"sigma":1.1,"fraction":.40}
    ]

def run_case(f):
    name=f["name"];h=f["h"];z=f["z"];n=f["counts"];sigma=f["sigma"]
    N=n.sum(axis=1);rows,m=z.shape
    K=rbf(h,h,sigma)
    G=K*(h@h.T)
    inv=np.linalg.inv(G)
    eig=np.linalg.eigvalsh(G)
    check(name+".strict_gram",eig[0]>1e-6,float(eig[0]),1e-6)
    floor=sum(N[i]*entropy(n[i]/N[i]) for i in range(rows))
    initial=loss_grad(z,n,np.zeros_like(z))[0]
    alpha=float(floor+f["fraction"]*(initial-floor))
    check(name+".slater_interval",floor<alpha<initial)
    lam,V,info=constrained(G,z,n,alpha)
    L,g,P=loss_grad(z,n,V)
    E=energy(inv,V)
    residual=inv@V+lam*g
    rmax=float(np.max(np.abs(residual)))
    D,R=dual(G,z,n,P,lam,alpha)
    check(name+".constraint_boundary",abs(L-alpha)<5e-9,float(L-alpha),5e-9)
    check(name+".stationarity",rmax<5e-9,rmax,5e-9)
    check(name+".zero_sum_gauge",np.max(np.abs(V.sum(axis=1)))<5e-9,
          float(np.max(np.abs(V.sum(axis=1)))),5e-9)
    check(name+".primal_dual_gap",abs(E-D)<2e-8,float(E-D),2e-8)
    A=inv@V
    interp=G@A
    check(name+".interpolation",np.max(np.abs(interp-V))<2e-10)
    normE=float(.5*np.sum(A*(G@A)))
    check(name+".representer_norm",abs(normE-E)<2e-10,float(normE-E),2e-10)
    for i in range(rows):
        W=sum(K[i,j]*np.outer(A[j],h[j]) for j in range(rows))
        check(name+".matrix_field_"+str(i),np.max(np.abs(W@h[i]-V[i]))<2e-10)
    c=np.linspace(-.2,.3,rows)
    V0=V-V.mean(axis=1,keepdims=True)
    gauge_gap=energy(inv,V0+c[:,None])-energy(inv,V0)-.5*m*float(c@inv@c)
    check(name+".gauge_energy_split",abs(gauge_gap)<2e-10,float(gauge_gap),2e-10)
    check(name+".gauge_loss",abs(loss_grad(z,n,V0+c[:,None])[0]-loss_grad(z,n,V0)[0])<2e-10)
    # An independent constrained optimizer starts at the unedited, infeasible zero point.
    scipy_calls={"fun":0,"jac":0}
    def fun(x):
        tick();scipy_calls["fun"]+=1
        return energy(inv,x.reshape(rows,m))
    def jac(x):
        tick();scipy_calls["jac"]+=1
        return (inv@x.reshape(rows,m)).ravel()
    constraint={"type":"ineq","fun":lambda x:alpha-loss_grad(z,n,x.reshape(rows,m))[0],
                "jac":lambda x:-loss_grad(z,n,x.reshape(rows,m))[1].ravel()}
    alt=minimize(fun,np.zeros(rows*m),jac=jac,constraints=[constraint],method="SLSQP",
                 options={"maxiter":500,"ftol":1e-12,"disp":False})
    altV=alt.x.reshape(rows,m);altL=loss_grad(z,n,altV)[0];altE=energy(inv,altV)
    check(name+".slsqp_success",alt.success,int(alt.status))
    check(name+".slsqp_feasible",altL<=alpha+1e-8,float(altL-alpha),1e-8)
    check(name+".slsqp_energy",abs(altE-E)<5e-7,float(altE-E),5e-7)
    # Use nonoptimal simplex points so the KL term is tested rather than always zero.
    fenchel=[]
    for label,Ptest in [
        ("uniform",np.full_like(P,1/m)),
        ("mixture",.65*P+.35*np.eye(m)[np.arange(rows)%m]),
        ("boundary",np.eye(m)[(np.arange(rows)+1)%m])]:
        Dtest,Rtest=dual(G,z,n,Ptest,lam,alpha)
        quadratic=E+lam*float(np.sum(Rtest*V))+.5*lam*lam*float(np.sum(Rtest*(G@Rtest)))
        divergence=lam*sum(N[i]*kl(Ptest[i],P[i]) for i in range(rows))
        left=E+lam*(L-alpha)-Dtest
        error=float(left-quadratic-divergence)
        check(name+".fenchel_"+label,abs(error)<1e-9,error,1e-9)
        check(name+".dual_bound_"+label,Dtest<=E+1e-8,float(Dtest-E),1e-8)
        fenchel.append({"point":label,"left":left,"quadratic":quadratic,"kl_term":divergence,"error":error})
    derivatives=[]
    B=np.linalg.cholesky(G);T=np.kron(B,np.eye(m))
    for factor in [.2,1.,2.]:
        ell=factor*lam
        v,details=solve_fixed(G,z,n,ell)
        loss,gg,pp=loss_grad(z,n,v)
        H=hessian(inv,pp,N,ell)
        s=float(gg.ravel()@np.linalg.solve(H,gg.ravel()))
        eps=min(.2*ell,1e-4*max(1.,ell))
        vp,_=solve_fixed(G,z,n,ell+eps);vm,_=solve_fixed(G,z,n,ell-eps)
        fdL=(loss_grad(z,n,vp)[0]-loss_grad(z,n,vm)[0])/(2*eps)
        fdE=(energy(inv,vp)-energy(inv,vm))/(2*eps)
        errL=abs(fdL+s)/max(1.,s)
        errE=abs(fdE-ell*s)/max(1.,ell*s)
        whiteH=T.T@H@T
        he=np.linalg.eigvalsh(whiteH)
        upper=1+ell*float(eig[-1])*float(N.max())/2
        check(name+".curvature_positive_"+str(factor),s>0,float(s))
        check(name+".loss_derivative_"+str(factor),errL<1e-4,float(errL),1e-4)
        check(name+".energy_derivative_"+str(factor),errE<1e-4,float(errE),1e-4)
        check(name+".white_spectrum_"+str(factor),he[0]>=1-1e-9 and he[-1]<=upper+1e-9,
              [float(he[0]),float(he[-1])],float(upper))
        derivatives.append({"lambda":ell,"sensitivity":s,"loss_fd":fdL,"energy_fd":fdE,
                            "loss_error":errL,"energy_error":errE})
    probes=np.vstack([h,np.array([[0.,0.,0.],[.2,.2,.2],[1.1,-.4,.3],[-1.2,.5,.4]])])
    probe_results=[]
    for i,x in enumerate(probes):
        beta=rbf(x[None,:],h,sigma)[0]*(h@x)
        MM=float(beta@inv@beta);qq=float(x@x)
        delta=beta@A
        bound=2*math.sqrt(max(0.,MM)*E)
        osc=float(np.max(delta)-np.min(delta))
        check(name+".schur_"+str(i),MM>=-1e-10 and MM<=qq+1e-10,MM,qq)
        check(name+".l2_propagation_"+str(i),np.linalg.norm(delta)<=math.sqrt(max(0.,2*MM*E))+1e-9)
        check(name+".osc_propagation_"+str(i),osc<=bound+1e-9,osc,bound)
        zp=np.linspace(-1.,1.,m)+.1*x.sum()
        pp=softmax(zp);qp=softmax(zp+delta)
        diff=-np.log(qp)+np.log(pp)
        kval=kl(pp,qp);tv=float(.5*np.sum(np.abs(pp-qp)))
        check(name+".nll_bound_"+str(i),np.max(np.abs(diff))<=bound+1e-9,float(np.max(np.abs(diff))),bound)
        check(name+".kl_bound_"+str(i),kval<=min(bound,bound*bound/8)+1e-9,kval,min(bound,bound*bound/8))
        check(name+".tv_bound_"+str(i),tv<=math.tanh(bound/4)+1e-9,tv,math.tanh(bound/4))
        probe_results.append({"h":x.tolist(),"M":MM,"q":qq,"bound":bound,"osc":osc,
                              "maximum_abs_nll":float(np.max(np.abs(diff))),"kl":kval,"tv":tv})
    perturbation=[]
    eps=.02*float(eig[0])
    for sign in [-1.,1.]:
        Gt=G.copy();Gt[0,0]+=sign*eps
        Dt,_=dual(Gt,z,n,P,lam,alpha)
        precise=.5*lam*lam*eps*float(np.sum(R*R))
        coarse=lam*lam*eps*float(np.sum(N*N))
        check(name+".gram_perturbation_"+str(sign),abs(Dt-D)<=precise+1e-9,float(abs(Dt-D)),precise)
        check(name+".gram_coarse_"+str(sign),precise<=coarse+1e-12,precise,coarse)
        check(name+".corrected_lower_"+str(sign),Dt-precise<=D+1e-9,float(Dt-precise-D),1e-9)
        perturbation.append({"sign":sign,"epsilon":eps,"dual_change":Dt-D,
                             "precise_bound":precise,"coarse_bound":coarse})
    out={"name":name,"h":h.tolist(),"z":z.tolist(),"counts":n.tolist(),"sigma":sigma,
         "gram":G.tolist(),"gram_eigenvalues":eig.tolist(),"alpha":alpha,
         "loss_infimum":floor,"initial_loss":initial,"lambda":lam,"V":V.tolist(),"A":A.tolist(),
         "loss":L,"energy":E,"stationarity_max":rmax,"dual":D,"gap":E-D,
         "fixed_lambda_info":info,"fenchel":fenchel,"derivatives":derivatives,
         "propagation":probe_results,"perturbation":perturbation,
         "slsqp":{"success":bool(alt.success),"status":int(alt.status),"message":str(alt.message),
                  "nit":int(alt.nit),"energy":altE,"loss":altL,"calls":scipy_calls}}
    if name=="four_onehot":
        dl,dv,_=constrained(np.diag(np.diag(G)),z,n,alpha)
        dg=loss_grad(z,n,dv)[1]
        residual_true=float(np.max(np.abs(inv@dv+dl*dg)))
        check(name+".diagonal_does_not_solve_coupled",residual_true>1e-5,residual_true,1e-5)
        out["diagonal_comparison"]={"lambda":dl,"true_energy":energy(inv,dv),
                                   "coupled_energy":E,"true_residual_max":residual_true}
    return out

def main():
    global DEADLINE
    parser=argparse.ArgumentParser();parser.add_argument("--output",required=True)
    args=parser.parse_args()
    output=pathlib.Path(args.output);output.mkdir(parents=True,exist_ok=True)
    if (output/"RESULTS.json").exists():
        raise RuntimeError("create-only result already exists")
    root=pathlib.Path(__file__).resolve().parent
    manifest=json.loads((root/"SOURCE_MANIFEST.json").read_text())
    identities={}
    for p,item in manifest["files"].items():
        data=(root/p).read_bytes();sha=hashlib.sha256(data).hexdigest()
        if len(data)!=item["bytes"] or sha!=item["sha256"]: raise RuntimeError("source identity mismatch "+p)
        identities[p]={"bytes":len(data),"sha256":sha}
    start=time.monotonic();cpu=time.process_time();DEADLINE=start+20
    results=[];errors=[];constant_kernel_completed=False
    try:
        for f in fixtures(): results.append(run_case(f))
        hh=np.array([[1.,0.],[0.,1.],[1.,1.]])
        G=hh@hh.T
        check("constant_kernel.rank",int(np.linalg.matrix_rank(G))==2,int(np.linalg.matrix_rank(G)),2)
        values=[]
        for a in np.linspace(-4.,4.,9):
            for b in np.linspace(-4.,4.,9):
                tick()
                prob=math.exp(-np.logaddexp(0.,-a)-np.logaddexp(0.,-b)-np.logaddexp(0.,a+b))
                check("constant_kernel.jensen_"+str(len(values)),prob<=.125+1e-14,float(prob),.125)
                values.append(float(prob))
        check("constant_kernel.attained",abs(max(values)-.125)<=1e-14,float(max(values)),1e-14)
        tick()
        constant_kernel_completed=True
    except Exception as exc:
        errors.append({"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()})
    completed=len(results)==3 and constant_kernel_completed and not errors
    result={"schema":"pft.shared-kernel-field.synthetic.v2","completed":completed,
        "process_finished":True,"all_fixtures_completed":len(results)==3,
        "constant_kernel_completed":constant_kernel_completed,
        "all_checks_passed":completed and all(x["passed"] for x in CHECKS),
        "scope":"fixed tiny deterministic F64 diagnostics; not outward arithmetic, a model run, or a speed comparison",
        "counts":COUNTS,"checks_count":len(CHECKS),"checks":CHECKS,"cases":results,"errors":errors,
        "source_manifest_sha256":hashlib.sha256((root/"SOURCE_MANIFEST.json").read_bytes()).hexdigest(),
        "source_files":identities,"wall_seconds":time.monotonic()-start,"cpu_seconds":time.process_time()-cpu,
        "peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "versions":{"python":sys.version.split()[0],"numpy":np.__version__,"scipy":scipy.__version__},
        "model_calls":0,"real_dataset_reads":0,"new_population_draws":0,"automatic_retries":0}
    data=(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()
    with (output/"RESULTS.json").open("xb") as out: out.write(data)
    print(json.dumps({"completed":completed,"passed":result["all_checks_passed"],
                      "checks":len(CHECKS),"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
                      "wall_seconds":result["wall_seconds"],"cpu_seconds":result["cpu_seconds"]}))
    return 0 if result["all_checks_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
