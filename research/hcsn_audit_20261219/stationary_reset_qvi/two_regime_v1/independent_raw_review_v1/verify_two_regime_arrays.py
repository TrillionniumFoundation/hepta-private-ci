"""Independent read-only two-regime evidence audit.
No producer/reference imports or execution, no W, numerical root, solve or SVD.
Saved roots are checked by elementary defining equations at 120 working digits.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sys
import tarfile
import time
import traceback
sys.dont_write_bytecode=True
import numpy as np
import mpmath as mp

COMMIT="8f1d1ff6c0d6dab17a9ef1bf4395cf0f158ddf1e"
MANIFEST="017332d0e3559291112a1a9d42e686f55809d9ddacdfafcc3abda44c9149e89e"
EXECUTION_FREEZE="faf89add074b4aa760dd32f47562280290ed16ad1896836b98cdf2fd03b386f7"
ARCHIVE_SHA="4a8f701b6d6f10234c680c54661c4f692d68d2c1ca3e035840a83bc0ac35886f"
PARAMS=("drift","diffusion","discount","refractory","reset_level","reward_center","reward_slope","event_cost")
SMOOTH_J={"value":"value_parameter_jacobian","surplus":"surplus_parameter_jacobian","smooth_risk":"risk_parameter_jacobian"}
EVENT_J={"discounted_first_event":"first_event_parameter_jacobian","discounted_count":"count_parameter_jacobian"}
EXPECTED=dict(boundary=135,evaluate=134,event_forward=138,event_jacobian=14,diagnostics=6,
              mp_reference=6,fd_parameter_pairs=64,main_cases_completed=4,seam_neighbors_completed=2,legacy_points=1)
DPS=120

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False);f.write("\n")

def save_arrays(path,values):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f: np.savez_compressed(f,**values)

def identity(path,name=None):
    b=path.read_bytes()
    return dict(file=name or path.name,bytes=len(b),sha256=hashlib.sha256(b).hexdigest())

def maximum(a):
    a=np.asarray(a)
    return float(np.max(np.abs(a))) if a.size else 0.

def array_ids(d):
    return {k:dict(shape=list(v.shape),dtype=v.dtype.str,
                   sha256=hashlib.sha256(np.ascontiguousarray(v).tobytes()).hexdigest())
            for k,v in sorted(d.items())}

class Checks:
    def __init__(self): self.rows=[]
    def check(self,name,passed,**details):
        self.rows.append(dict(check=name,passed=bool(passed),**details))
    def close(self,name,x,y,atol=2e-10,rtol=2e-9):
        x,y=np.asarray(x,dtype=float),np.asarray(y,dtype=float)
        valid=x.shape==y.shape and np.isfinite(x).all() and np.isfinite(y).all()
        err=np.abs(x-y) if valid else np.empty(0);lim=atol+rtol*np.abs(y)
        frac=None
        if valid and err.size and not np.any((lim==0)&(err!=0)):
            frac=maximum(np.divide(err,lim,out=np.zeros_like(err),where=lim!=0))
        self.check(name,valid and np.all(err<=lim),maximum_absolute_error=maximum(err) if valid else None,
                   maximum_error_fraction=frac)
    def same(self,name,x,y):
        if isinstance(y,dict):
            self.check(name+"/keys",isinstance(x,dict) and set(x)==set(y))
            if isinstance(x,dict):
                for k in sorted(set(x)&set(y)): self.same(name+"/"+k,x[k],y[k])
        elif isinstance(y,np.ndarray):
            z=np.asarray(x);valid=z.shape==y.shape and z.dtype==y.dtype
            self.check(name,valid and np.array_equal(z,y),actual_shape=list(z.shape),expected_shape=list(y.shape))
        elif isinstance(y,(list,tuple)):
            self.check(name+"/length",isinstance(x,(list,tuple)) and len(x)==len(y))
            if isinstance(x,(list,tuple)):
                for i,(u,v) in enumerate(zip(x,y)): self.same(name+"/"+str(i),u,v)
        else:
            if isinstance(y,np.generic): y=y.item()
            self.check(name,x==y and (type(x) is type(y) or isinstance(x,(int,float)) and isinstance(y,(int,float))))
    def mpclose(self,name,x,y,tolerance="1e-85"):
        error=abs(x-y);limit=mp.mpf(tolerance)*(1+abs(y))
        self.check(name,error<=limit,mp_absolute_error=mp.nstr(error,45),
                   mp_error_fraction=mp.nstr(error/limit,45))

class Gates:
    def __init__(self): self.rows=[]
    def check(self,name,passed,**details):
        self.rows.append(dict(check=name,passed=bool(passed),**details))
    def close(self,name,actual,expected,atol,rtol=0.):
        a=np.asarray(actual,dtype=float);e=np.asarray(expected,dtype=float)
        valid=a.shape==e.shape and np.isfinite(a).all() and np.isfinite(e).all()
        error=np.abs(a-e) if valid else np.empty(0);limit=atol+rtol*np.abs(e)
        self.check(name,valid and np.all(error<=limit),
            max_absolute_error=float(np.max(error)) if valid and error.size else None,
            max_error_fraction=float(np.max(error/limit)) if valid and error.size else None)

def mfloat(x): return mp.mpf(float(x))
def vec(i): return mp.matrix([int(j==i) for j in range(8)])
def farray(x): return np.asarray(x,dtype=float)
def mpstrings(value):
    if isinstance(value,dict): return {k:mpstrings(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [mpstrings(v) for v in value]
    if isinstance(value,mp.matrix): return [mp.nstr(v,DPS,strip_zeros=False) for v in value]
    if value is None or isinstance(value,(bool,int,str)): return value
    return mp.nstr(value,DPS,strip_zeros=False)

def physical(parameters,y_saved):
    """Evaluate defining identities at a saved candidate; never update its root."""
    p=[mfloat(parameters[k]) for k in PARAMS]
    mu,sigma,rho,r,H,c,a,K=p
    basis=[vec(i) for i in range(8)]
    dmu,dsigma,drho,dr,dH,dc,da,dK=basis
    disc=mp.sqrt(mu*mu+2*sigma*sigma*rho)
    lam=(mu+disc)/(sigma*sigma)
    q=mp.exp(-rho*r);eps=-mp.expm1(-rho*r)
    h=H-c+mu/rho
    delta=eps*(1+lam*h)+lam*rho*K/a
    dlam=(lam*dmu+drho-sigma*lam*lam*dsigma)/disc
    dq=-q*(r*drho+rho*dr)
    dh=dH-dc+dmu/rho-mu*drho/(rho*rho)
    ddelta=-(1+lam*h)*dq+eps*(h*dlam+lam*dh)+rho*K/a*dlam+lam*K/a*drho+lam*rho/a*dK-lam*rho*K/(a*a)*da
    y=mp.mpf(y_saved);yp=max(y,mp.mpf(0))
    F=mp.expm1(-yp)+yp
    D=eps+q*(-mp.expm1(-yp))
    residual=eps*y+q*F-delta
    # One C1 expression covers positive, negative and zero candidate y.
    dy=(ddelta+(y-F)*dq)/D
    b=H-y/lam;db=dH-dy/lam+y*dlam/(lam*lam)
    g=a/rho;dg=da/rho-a*drho/(rho*rho)
    k=g/lam;dk=dg/lam-g*dlam/(lam*lam)
    intercept=b-c+mu/rho+1/lam
    A=g*intercept
    dA=dg*intercept+g*(db-dc+dmu/rho-mu*drho/(rho*rho)-dlam/(lam*lam))
    dD=(-mp.exp(-yp)*dq+q*mp.exp(-yp)*dy) if y>0 else -dq
    return dict(parameters=p,lambda_=lam,q=q,epsilon=eps,h=h,delta=delta,chi=delta+q,y=y,
        boundary=b,denominator=D,value_at_boundary=A,prefactor=k,
        lambda_jacobian=dlam,q_jacobian=dq,delta_jacobian=ddelta,y_jacobian=dy,
        boundary_jacobian=db,denominator_jacobian=dD,value_at_boundary_jacobian=dA,
        prefactor_jacobian=dk,root_residual=residual,root_error_bound=abs(residual)/eps,
        lambda_residual=sigma*sigma*lam*lam/2-mu*lam-rho,
        branch="positive_gap" if delta>0 else "immediate_cycle",delta_sign=int(mp.sign(delta)))

def state_reference(model,state):
    lam=model["lambda_"];D=model["denominator"];k=model["prefactor"];A=model["value_at_boundary"]
    g=model["parameters"][6]/model["parameters"][2]
    outputs={name:[] for name in ("state","margin","z","value","surplus","smooth_risk",
                                  "discounted_first_event","discounted_count")}
    jac={name:[] for name in ("value","surplus","smooth_risk","discounted_first_event","discounted_count")}
    dx={name:[] for name in jac};active=[]
    for original in state:
        x=mfloat(original);s=x-model["boundary"];on=s>0;sp=max(s,mp.mpf(0));z=lam*sp
        R=mp.exp(-z);F=mp.expm1(-z)+z;difference=-mp.expm1(-z)
        C=k*F;P=(1+z)*R;U=A+C;N=R/D
        dz=sp*model["lambda_jacobian"]-lam*model["boundary_jacobian"] if on else mp.matrix([0]*8)
        dC=F*model["prefactor_jacobian"]+k*difference*dz
        dP=-z*R*dz;dU=model["value_at_boundary_jacobian"]+dC
        dR=-R*dz;dN=N*(-dz-model["denominator_jacobian"]/D)
        Cx=g*difference;Px=-lam*z*R;Rx=-lam*R if on else mp.mpf(0)
        row=dict(state=x,margin=s,z=z,value=U,surplus=C,smooth_risk=P,
                 discounted_first_event=R,discounted_count=N)
        for key,value in row.items():outputs[key].append(value)
        for key,value in (("value",dU),("surplus",dC),("smooth_risk",dP),
                          ("discounted_first_event",dR),("discounted_count",dN)):jac[key].append(list(value))
        for key,value in (("value",Cx),("surplus",Cx),("smooth_risk",Px),
                          ("discounted_first_event",Rx),("discounted_count",Rx/D)):dx[key].append(value)
        active.append(bool(on))
    return dict(values=outputs,jacobians=jac,state_derivatives=dx,active=active)

class Audit:
    def __init__(self,root,out,archive):
        self.root,self.out,self.archive=root,out,archive
        self.results=root/"results_original_v1";self.controller=root/"execution_original_v1"
        self.cfg=read(root/"protocol.json")
        self.a,self.g=Checks(),Gates()
        self.npz={};self.loaded={};self.physics={};self.references={}
        self.counts={k:0 for k in EXPECTED};self.counts["successful_mp_lambert_calls"]=0
        self.rejections=[];self.case_summaries=[];self.exceptions=[]
        self.maxima=dict(native_physical_root_bound=0.,native_math_value_error=0.,native_math_jacobian_error=0.,
                         smooth_fd_error=0.,event_fd_error=0.,boundary_fd_error=0.)
        with tarfile.open(archive,"r:gz") as tf:
            self.member_names=[m.name for m in tf.getmembers() if m.name!="ORIGINAL_MEMBER_IDENTITIES.json"]
    def inventory(self):
        return [identity(self.root/name,name) for name in sorted(self.member_names)]
    def arrays(self,relative):
        if relative not in self.npz:
            with np.load(self.results/relative,allow_pickle=False) as z:
                d={k:z[k].copy() for k in z.files}
            self.a.check("arrays/"+relative+"/not_object",all(v.dtype.kind!="O" for v in d.values()))
            self.a.check("arrays/"+relative+"/finite",all(np.isfinite(v).all() for v in d.values() if v.dtype.kind in "biufc"))
            self.npz[relative]=d
        return self.npz[relative]
    def load(self,name):
        if name not in self.loaded:
            meta=read(self.results/(name+".json"))
            path=name+".npz";arrays=self.arrays(path) if (self.results/path).exists() else {}
            used=[]
            def join(v,label):
                if isinstance(v,dict) and set(v)=={"npz_key","shape","dtype"}:
                    key=v["npz_key"];a=arrays[key];used.append(key)
                    self.a.check("metadata/"+name+"/"+label,list(a.shape)==v["shape"] and a.dtype.str==v["dtype"])
                    return a
                if isinstance(v,dict): return {k:join(x,label+"/"+k) for k,x in v.items()}
                if isinstance(v,list): return [join(x,label+"/"+str(i)) for i,x in enumerate(v)]
                return v
            answer=join(meta,"")
            self.a.check("metadata/"+name+"/array_coverage",set(used)==set(arrays) and len(used)==len(set(used)))
            self.loaded[name]=answer
        return self.loaded[name]

    def model(self,parameters,boundary):
        key=tuple(float(parameters[k]) for k in PARAMS)+(float(boundary["y"]),)
        if key not in self.physics:
            with mp.workdps(DPS):
                model=physical(parameters,mfloat(boundary["y"]))
                bound=model["root_error_bound"]
                self.a.check("native_root/"+str(len(self.physics))+"/physical_residual_bound",
                    bound<=4*(mp.mpf("2e-13")+mp.mpf("2e-13")*abs(model["y"])),
                    high_precision_bound=mp.nstr(bound,60))
                self.maxima["native_physical_root_bound"]=max(self.maxima["native_physical_root_bound"],float(bound))
                saved=mpstrings(model)
            write(self.out/"independent_math"/("boundary_"+str(len(self.physics))+".json"),
                  dict(parameter_binary64_hex={k:float(parameters[k]).hex() for k in PARAMS},
                       candidate_y_binary64_hex=float(boundary["y"]).hex(),model=saved,
                       scope="Saved candidate checked by defining residual; no root update or solve."))
            self.physics[key]=model
        return self.physics[key]

    def math_boundary(self,name,b,legacy=False):
        p=b["parameters"];a=self.a
        with mp.workdps(DPS):
            m=self.model(p,b)
            mapping={"lambda":"lambda_","q":"q","chi":"chi","y":"y","boundary":"boundary",
                "renewal_denominator":"denominator","value_at_boundary":"value_at_boundary",
                "epsilon":"epsilon","h":"h","delta":"delta","prefactor":"prefactor"}
            for key,ref in mapping.items():
                if key in b:a.close(name+"/math/"+key,b[key],float(m[ref]))
            mapping_j={"lambda_jacobian":"lambda_jacobian","q_jacobian":"q_jacobian",
                "delta_jacobian":"delta_jacobian","y_jacobian":"y_jacobian",
                "boundary_jacobian":"boundary_jacobian","value_at_boundary_jacobian":"value_at_boundary_jacobian",
                "prefactor_jacobian":"prefactor_jacobian"}
            for key,ref in mapping_j.items():
                if key in b:
                    target=np.asarray(list(m[ref]),dtype=float)
                    a.close(name+"/math/"+key,b[key],target)
                    self.maxima["native_math_jacobian_error"]=max(self.maxima["native_math_jacobian_error"],maximum(b[key]-target))
            if "denominator_jacobian" in b and b["denominator_jacobian"] is not None:
                a.close(name+"/math/denominator_jacobian",b["denominator_jacobian"],list(m["denominator_jacobian"]))
            a.close(name+"/reset_gap",b["reset_gap"],b["y"]/b["lambda"],2e-13,2e-13)
            mu,sigma,rho=p["drift"],p["diffusion"],p["discount"]
            a.close(name+"/math/discriminant",b["discriminant"],float(mp.sqrt(mfloat(mu)**2+2*mfloat(sigma)**2*mfloat(rho))))
            if legacy:
                w=mfloat(b["lambert_w0"]);arg=mfloat(b["lambert_argument"])
                a.check(name+"/legacy_W_principal_branch",-1<w<0)
                a.close(name+"/legacy_W_equation",float(w*mp.exp(w)),float(arg),2e-14,2e-14)
                a.close(name+"/legacy_argument",float(arg),float(-m["q"]*mp.exp(-m["chi"])),2e-14,2e-14)
                a.close(name+"/legacy_y_identity",b["y"],b["chi"]+b["lambert_w0"],2e-14,2e-14)
                return
            lam,q,eps,y,delta=(b[k] for k in ("lambda","q","epsilon","y","delta"))
            fy=mp.expm1(-max(mfloat(y),0))+max(mfloat(y),0)
            residual=mfloat(eps)*mfloat(y)+mfloat(q)*fy-mfloat(delta)
            a.close(name+"/stored_native_operand_root_residual",b["root_residual"],float(residual),2e-14,2e-14)
            a.close(name+"/scaled_residual_identity",b["scaled_root_residual"],abs(b["root_residual"])/eps,0.,0.)
            a.close(name+"/root_tolerance_identity",b["root_tolerance"],2e-13+2e-13*abs(y),0.,0.)
            a.close(name+"/y_midpoint",y,float(b["bracket_final"][0]+(b["bracket_final"][1]-b["bracket_final"][0])/2),0.,0.)
            a.check(name+"/root_iteration_domain",isinstance(b["iterations"],int) and 0<=b["iterations"]<=96)
            a.check(name+"/native_branch",b["branch"]==("positive_gap" if delta>0 else "immediate_cycle"))
            a.check(name+"/regime_uncertainty",b["regime_uncertain"]==(abs(delta)<=b["regime_uncertainty_band"]))
            gap_term=eps*(1+lam*b["h"]);cost_term=lam*rho*p["event_cost"]/p["reward_slope"]
            a.close(name+"/native_stable_delta",delta,math.fsum((gap_term,cost_term)),0.,0.)
            a.close(name+"/regime_band",b["regime_uncertainty_band"],64*np.finfo(float).eps*max(1.,abs(gap_term)+abs(cost_term)),0.,0.)
            initial,final=b["bracket_initial"],b["bracket_final"]
            a.check(name+"/bracket_nesting",initial[0]<=final[0]<=y<=final[1]<=initial[1])
            a.check(name+"/denominator_J_availability",(b["denominator_jacobian"] is None)==b["regime_uncertain"]==(not b["denominator_jacobian_available"]))
            a.close(name+"/denominator_stable_identity",b["renewal_denominator"],eps+q*(-math.expm1(-max(y,0.))),0.,0.)
            a.close(name+"/rounded_q_epsilon_diagnostic",b["q_plus_epsilon_minus_one"],q+eps-1.,0.,0.)
            a.close(name+"/native_delta_chi",b["chi"],delta+q,0.,0.)
            a.close(name+"/native_dchi",b["chi_jacobian"],b["delta_jacobian"]+b["q_jacobian"],0.,0.)
            a.close(name+"/delta_alias",b["regime_margin"],delta,0.,0.)
            if delta>0:
                a.check(name+"/positive_root_method",b["method"]=="stable_positive_bracket")
                a.close(name+"/initial_bracket",b["bracket_initial"],[delta,min(delta/eps,delta+q)],0.,0.)
                endpoints=[float(mfloat(eps)*mfloat(v)+mfloat(q)*(mp.expm1(-mfloat(v))+mfloat(v))-mfloat(delta)) for v in b["bracket_initial"]]
                endpoint_key="initial_endpoint_residuals"
                a.close(name+"/initial_endpoint_residuals",b[endpoint_key],endpoints,2e-14,2e-14)
                a.check(name+"/engineering_endpoint_signs",b[endpoint_key][0]<=b["endpoint_roundoff_allowance"] and b[endpoint_key][1]>=-b["endpoint_roundoff_allowance"])
                a.close(name+"/y_partial_delta",b["y_partial_delta"],1/b["renewal_denominator"],0.,0.)
                a.close(name+"/y_partial_q",b["y_partial_q_at_fixed_delta"],-math.expm1(-y)/b["renewal_denominator"],0.,0.)
            else:
                a.check(name+"/cyclic_method_iterations",b["method"]=="analytic_cycle" and b["iterations"]==0)
                a.close(name+"/cyclic_y",y,delta/eps,0.,0.)
                a.close(name+"/cyclic_initial_bracket",b["bracket_initial"],[y,y],0.,0.)
                a.close(name+"/y_partial_delta",b["y_partial_delta"],1/eps,0.,0.)
                a.close(name+"/y_partial_q",b["y_partial_q_at_fixed_delta"],delta/(eps*eps),0.,0.)
            ratio=b["prefactor"]*b["root_residual"]/eps
            a.close(name+"/stored_intercept_residual_prediction",b["scaled_root_intercept_prediction"],ratio,0.,0.)
            a.close(name+"/stored_intercept_difference",b["intercept_identity_difference"],b["value_at_boundary"]-b["linear_intercept_diagnostic"],0.,0.)
            a.close(name+"/intercept_root_identity",b["intercept_identity_difference"],ratio,2e-13,2e-13)

    def math_state(self,name,kind,x,b,result):
        p=b["parameters"];a=self.a
        with mp.workdps(DPS):
            model=self.model(p,b);ref=state_reference(model,x)
            if kind=="evaluate":
                fields=SMOOTH_J
                statekeys={"value":"value_state_derivative","surplus":"surplus_state_derivative","smooth_risk":"risk_state_derivative"}
            else:
                fields=EVENT_J
                statekeys={"discounted_first_event":"first_event_state_derivative","discounted_count":"count_state_derivative"}
            for key,jkey in fields.items():
                target=farray(ref["values"][key])
                a.close(name+"/math/"+key,result[key],target)
                self.maxima["native_math_value_error"]=max(self.maxima["native_math_value_error"],maximum(result[key]-target))
                if jkey in result:
                    target=farray(ref["jacobians"][key]);a.close(name+"/math/"+jkey,result[jkey],target)
                    self.maxima["native_math_jacobian_error"]=max(self.maxima["native_math_jacobian_error"],maximum(result[jkey]-target))
                if statekeys[key] in result:a.close(name+"/math/"+statekeys[key],result[statekeys[key]],ref["state_derivatives"][key])
            margin=np.asarray(x)-b["boundary"];active=margin>0;z=b["lambda"]*np.maximum(margin,0.)
            a.same(name+"/saved_state",result["state"],np.asarray(x))
            a.same(name+"/native_margin",result["margin"],margin)
            a.same(name+"/native_active",result["active"],active)
            a.same(name+"/native_z",result["z"],z)
            if kind!="evaluate":
                scale=np.maximum.reduce((np.ones_like(x),np.abs(x),np.full_like(x,abs(b["boundary"])),np.full_like(x,1/b["lambda"])))
                band=64*np.finfo(float).eps*scale
                a.same(name+"/state_band",result["state_uncertainty_band"],band)
                a.same(name+"/state_uncertain",result["state_uncertain"],abs(margin)<=band)
                a.check(name+"/regime_uncertain",result["regime_uncertain"]==b["regime_uncertain"])
                a.close(name+"/event_count_identity",result["discounted_count"],result["discounted_first_event"]/b["renewal_denominator"],0.,0.)
            else:
                a.close(name+"/base_value_alias",result["value_at_boundary"],b["value_at_boundary"],0.,0.)
                a.same(name+"/base_value_J_alias",result["value_at_boundary_jacobian"],b["value_at_boundary_jacobian"])
            key=(tuple(float(p[k]) for k in PARAMS),float(b["y"]),tuple(float(v) for v in x))
            if key not in self.references:
                number=len(self.references);self.references[key]=number
                write(self.out/"independent_math"/("state_"+str(number)+".json"),
                    dict(parameter_binary64_hex={k:float(p[k]).hex() for k in PARAMS},
                         state_binary64_hex=[float(v).hex() for v in x],
                         saved_candidate_y=float(b["y"]).hex(),reference=mpstrings(ref)))

    def math_diagnostics(self,name,x,b,result):
        p=b["parameters"]
        with mp.workdps(DPS):
            model=self.model(p,b);ref=state_reference(model,x);reset=state_reference(model,[p["reset_level"]])
            obs=-mfloat(p["event_cost"])+model["q"]*reset["values"]["value"][0]
            generator=[];obstacle=[]
            native_active=(np.asarray(x)-b["boundary"])>0
            for i,point in enumerate(x):
                # The diagnostic declares action-side curvature at the numerical threshold.
                curvature=mfloat(p["reward_slope"])/mfloat(p["discount"])*model["lambda_"]*mp.exp(-ref["values"]["z"][i]) if native_active[i] else mp.mpf(0)
                gen=mfloat(p["drift"])*ref["state_derivatives"]["value"][i]+mfloat(p["diffusion"])**2/2*curvature-mfloat(p["discount"])*ref["values"]["value"][i]+mfloat(p["reward_slope"])*(mfloat(point)-mfloat(p["reward_center"]))
                generator.append(gen);obstacle.append(obs-ref["values"]["value"][i])
            self.a.close(name+"/math/generator",result["generator_residual"],generator,2e-9,2e-9)
            self.a.close(name+"/math/obstacle",result["obstacle_residual"],obstacle,2e-9,2e-9)
            self.a.close(name+"/qvi_max_identity",result["qvi_residual"],np.maximum(result["generator_residual"],result["obstacle_residual"]),0.,0.)
            self.a.close(name+"/math/reset_value",result["reset_value"],float(reset["values"]["value"][0]))
            self.a.close(name+"/math/obstacle_value",result["obstacle"],float(obs))
            self.a.close(name+"/matching_identity",result["value_matching_residual"],b["value_at_boundary"]-result["obstacle"],0.,0.)
            action=-p["discount"]*b["value_at_boundary"]+p["reward_slope"]*(b["boundary"]-p["reward_center"])
            ideal=-p["reward_slope"]*p["diffusion"]**2*b["lambda"]/(2*p["discount"])
            self.a.close(name+"/action_side_boundary",result["action_generator_at_boundary"],action,0.,0.)
            self.a.close(name+"/ideal_action_limit",result["ideal_action_generator_limit"],ideal,0.,0.)
            self.a.close(name+"/right_curvature",result["continuation_curvature_right_at_boundary"],p["reward_slope"]*b["lambda"]/p["discount"],0.,0.)

    def call(self,name,kind,*args,rejection=None):
        inp={"parameters":args[0]} if kind=="boundary" else {"state":np.asarray(args[0]),"boundary_state":args[1]}
        self.a.same(name+"/input_identity",self.load(name+"_input"),inp)
        self.counts[kind]+=1
        failure_path=self.results/(name+"_failure.json")
        if failure_path.exists():
            failure=read(failure_path)
            accepted=(rejection is not None and failure["exception_type"]=="DerivativeUnavailable" and failure["reason"]==rejection)
            self.g.check(name+"_outcome",accepted,expected_rejection=rejection,**failure)
            self.a.check(name+"/declared_actual_rejection",accepted)
            b=args[1];x=np.asarray(args[0])
            scale=np.maximum.reduce((np.ones_like(x),abs(x),np.full_like(x,abs(b["boundary"])),np.full_like(x,1/b["lambda"])))
            reason=("regime_seam_uncertainty" if b["regime_uncertain"] or b["denominator_jacobian"] is None
                else "state_threshold_uncertainty" if np.any(abs(x-b["boundary"])<=64*np.finfo(float).eps*scale) else None)
            self.a.check(name+"/independent_guard_reason",reason==rejection)
            self.a.check(name+"/traceback_retained",isinstance(failure["traceback"],str) and "DerivativeUnavailable" in failure["traceback"])
            self.rejections.append(dict(name=name,reason=rejection,state=[float(v) for v in x]))
            return None
        result=self.load(name+"_output")
        self.g.check(name+"_outcome",rejection is None,expected_rejection=rejection)
        self.a.check(name+"/no_expected_rejection_lost",rejection is None)
        if kind=="boundary":self.math_boundary(name,result)
        elif kind in ("evaluate","event_forward","event_jacobian"):
            self.math_state(name,kind,np.asarray(args[0]),args[1],result)
            if kind=="event_jacobian":self.a.check(name+"/outside_joint_guard",not args[1]["regime_uncertain"] and not np.any(result["state_uncertain"]))
        elif kind=="diagnostics":self.math_diagnostics(name,np.asarray(args[0]),args[1],result)
        return result

    def oracle(self,name,p,x):
        self.a.same(name+"/MP_input_identity",self.load(name+"_mp_input"),
                    {"parameters":p,"state":np.asarray(x)})
        saved=read(self.results/(name+"_mp_reference.json"))
        self.a.check(name+"/MP_precision_declaration",saved["working_decimal_precision"]==100 and saved["serialized_digits"]==100)
        r=saved["reference"];self.counts["mp_reference"]+=1
        self.a.same(name+"/MP_parameter_hex",r["parameter_binary64_hex"],{k:float(p[k]).hex() for k in PARAMS})
        self.a.same(name+"/MP_state_hex",r["state_binary64_hex"],[float(v).hex() for v in x])
        with mp.workdps(DPS):
            model=physical(p,mp.mpf(r["y"]));reference=state_reference(model,x)
            self.a.check(name+"/MP_root_verified_without_solve",
                model["root_error_bound"]<=mp.mpf("1e-85")*(1+abs(model["y"])),
                absolute_error_bound=mp.nstr(model["root_error_bound"],80))
            self.a.check(name+"/MP_root_regime",model["y"]>0 if model["delta"]>0 else model["y"]<=0)
            mapping={"lambda":"lambda_","q":"q","epsilon":"epsilon","delta":"delta","chi":"chi",
                     "y":"y","boundary":"boundary","renewal_denominator":"denominator",
                     "value_at_boundary":"value_at_boundary","lambda_residual":"lambda_residual","root_residual":"root_residual"}
            parsed=dict(r)
            for key,other in mapping.items():
                parsed[key]=mp.mpf(r[key])
                self.a.mpclose(name+"/MP_scalar/"+key,parsed[key],model[other])
            for i,value in enumerate(r["physical_parameters"]):
                self.a.mpclose(name+"/MP_actual_parameter_"+str(i),mp.mpf(value),mfloat(p[PARAMS[i]]))
            for key in ("boundary_jacobian","value_at_boundary_jacobian"):
                parsed[key]=[mp.mpf(v) for v in r[key]]
                for j,(actual,expected) in enumerate(zip(parsed[key],list(model[key]))):
                    self.a.mpclose(name+"/MP_J/"+key+"/"+str(j),actual,expected)
                self.a.check(name+"/MP_J_shape/"+key,len(parsed[key])==8)
            self.a.check(name+"/MP_branch_and_sign",r["branch"]==model["branch"] and r["delta_sign"]==model["delta_sign"])
            positive=model["delta"]>0
            self.a.check(name+"/MP_W_count_claim",r["successful_lambert_calls"]==int(positive))
            if positive:
                w=mp.mpf(r["lambert_w0"])
                self.a.check(name+"/MP_principal_W_branch",-1<w<0)
                self.a.mpclose(name+"/MP_W_equation",w*mp.exp(w),-model["q"]*mp.exp(-model["chi"]))
                self.a.mpclose(name+"/MP_W_y_identity",model["y"],model["chi"]+w)
            else:
                self.a.check(name+"/MP_no_cyclic_W",r["lambert_w0"] is None)
                mu,sigma,rho,rr,H,c,a,K=model["parameters"]
                cyclic=c-mu/rho-1/model["lambda_"]-rho*K/(a*model["epsilon"])
                self.a.mpclose(name+"/MP_independent_cyclic_boundary",model["boundary"],cyclic)
            self.counts["successful_mp_lambert_calls"]+=r["successful_lambert_calls"]
            parsed["values"]={};parsed["jacobians"]={};parsed["state_derivatives"]={}
            defined=[]
            for i,point in enumerate(x):
                defined.append(bool(model["delta"]!=0 and mfloat(point)!=model["boundary"]))
            self.a.same(name+"/MP_joint_event_derivative_definition",r["physical_event_derivative_defined"],defined)
            for key in r["values"]:
                parsed["values"][key]=[mp.mpf(v) for v in r["values"][key]]
                self.a.check(name+"/MP_value_shape/"+key,len(parsed["values"][key])==len(x))
                for i,value in enumerate(parsed["values"][key]):
                    self.a.mpclose(name+"/MP_value/"+key+"/"+str(i),value,reference["values"][key][i])
                parsed["jacobians"][key]=[];parsed["state_derivatives"][key]=[]
                for i,row in enumerate(r["jacobians"][key]):
                    event=key in EVENT_J
                    if event and not defined[i]:
                        self.a.check(name+"/MP_undefined_J/"+key+"/"+str(i),row is None and r["state_derivatives"][key][i] is None)
                        parsed["jacobians"][key].append(None);parsed["state_derivatives"][key].append(None)
                    else:
                        vals=[mp.mpf(v) for v in row];parsed["jacobians"][key].append(vals)
                        self.a.check(name+"/MP_J_columns/"+key+"/"+str(i),len(vals)==8)
                        for j,value in enumerate(vals):
                            self.a.mpclose(name+"/MP_J/"+key+"/"+str(i)+"/"+str(j),value,reference["jacobians"][key][i][j])
                        dx=mp.mpf(r["state_derivatives"][key][i]);parsed["state_derivatives"][key].append(dx)
                        self.a.mpclose(name+"/MP_state_J/"+key+"/"+str(i),dx,reference["state_derivatives"][key][i])
            write(self.out/"verified_MP"/(name+".json"),
                  dict(working_decimal_precision=DPS,model=mpstrings(model),reference=mpstrings(reference),
                       original_100_digit_root_checked_without_W_or_root_solve=True))
        return parsed

def point_gates(A,name,p,x,b,smooth,event,diagnostics,oracle,event_jac=None,event_indices=None):
    cfg=A.cfg;g=A.g;t=cfg["tolerances"]
    va,vr=t["mp_value_atol"],t["mp_value_rtol"];ja,jr=t["mp_jacobian_atol"],t["mp_jacobian_rtol"]
    for key in ("lambda","q","epsilon","delta","y","boundary","renewal_denominator","value_at_boundary"):
        g.close(name+"_mp_"+key,b[key],float(oracle[key]),va,vr)
    g.close(name+"_mp_boundary_jacobian",b["boundary_jacobian"],oracle["boundary_jacobian"],ja,jr)
    g.close(name+"_mp_base_value_jacobian",b["value_at_boundary_jacobian"],oracle["value_at_boundary_jacobian"],ja,jr)
    g.check(name+"_root_scaled_residual",b["scaled_root_residual"]<=b["root_tolerance"],scaled_residual=b["scaled_root_residual"],tolerance=b["root_tolerance"])
    g.check(name+"_root_final_width",float(np.ptp(b["bracket_final"]))<=b["root_tolerance"])
    g.check(name+"_denominator_jacobian_availability",(b["denominator_jacobian"] is None)==b["regime_uncertain"])
    if not b["regime_uncertain"]:g.check(name+"_resolved_branch_matches_mp",b["branch"]==oracle["branch"])
    facts=read(A.results/(name+"_regime_facts.json"))
    for key,expected in dict(native_delta=b["delta"],native_branch=b["branch"],
        native_regime_uncertain=b["regime_uncertain"],mp_delta_sign=oracle["delta_sign"],
        mp_branch=oracle["branch"],branch_equality_required=not b["regime_uncertain"]).items():
        A.a.same(name+"/regime_fact/"+key,facts[key],expected)
    for key,jkey in SMOOTH_J.items():
        g.close(name+"_mp_"+key,smooth[key],oracle["values"][key],va,vr)
        g.close(name+"_mp_j_"+key,smooth[jkey],oracle["jacobians"][key],ja,jr)
    for key,native in (("value","value_state_derivative"),("surplus","surplus_state_derivative"),("smooth_risk","risk_state_derivative")):
        g.close(name+"_mp_state_j_"+key,smooth[native],oracle["state_derivatives"][key],ja,jr)
    for key in EVENT_J:g.close(name+"_mp_"+key,event[key],oracle["values"][key],va,vr)
    if event_jac is not None:
        for key,jkey in EVENT_J.items():
            g.close(name+"_mp_event_j_"+key,event_jac[jkey],[oracle["jacobians"][key][i] for i in event_indices],ja,jr)
        for key,native in (("discounted_first_event","first_event_state_derivative"),("discounted_count","count_state_derivative")):
            g.close(name+"_mp_event_state_j_"+key,event_jac[native],[oracle["state_derivatives"][key][i] for i in event_indices],ja,jr)
    D=b["renewal_denominator"];R=event["discounted_first_event"];N=event["discounted_count"]
    ca,cr=t["cost_identity_atol"],t["cost_identity_rtol"]
    g.close(name+"_cost_boundary",b["boundary_jacobian"][7],-p["discount"]/(p["reward_slope"]*D),ca,cr)
    g.close(name+"_cost_base_value",b["value_at_boundary_jacobian"][7],-1/D,ca,cr)
    g.close(name+"_cost_value",smooth["value_parameter_jacobian"][:,7],-N,ca,cr)
    g.close(name+"_cost_call",smooth["surplus_parameter_jacobian"][:,7],(1-R)/D,ca,cr)
    scale=max(1.,float(np.max(np.abs(smooth["value"]))),float(np.max(np.abs(p["reward_slope"]*(x-p["reward_center"])))))
    qtol=t["qvi_atol"]+t["qvi_rtol"]*scale
    g.close(name+"_qvi",diagnostics["qvi_residual"],np.zeros_like(x),qtol)
    g.close(name+"_value_matching",diagnostics["value_matching_residual"],0.,qtol)
    g.check(name+"_generator_inequality",np.all(diagnostics["generator_residual"]<=qtol))
    g.check(name+"_obstacle_inequality",np.all(diagnostics["obstacle_residual"]<=qtol))

def fd_gates(A,name,p,x,b,smooth,event_jac):
    settings=A.cfg["finite_differences"];g=A.g
    c1=np.zeros(x.size,dtype=bool);c1[A.cfg["state_rule"]["threshold_index"]]=True
    if b["regime_uncertain"]:c1[:]=True
    indices=np.asarray(A.cfg["state_rule"]["event_interior_indices"],dtype=int)
    for step_index,base_step in enumerate(settings["base_steps"]):
        for j,parameter in enumerate(PARAMS):
            prefix=name+f"/fd_{step_index}_{j}"
            requested=base_step*max(1.,abs(p[parameter]));pair={};changed={}
            for side,sign in (("minus",-1),("plus",1)):
                pp=dict(p);pp[parameter]=p[parameter]+sign*requested;changed[side]=pp[parameter]
                pb=A.call(prefix+"_"+side+"_boundary","boundary",pp)
                ps=A.call(prefix+"_"+side+"_smooth","evaluate",x,pb)
                pe=A.call(prefix+"_"+side+"_event","event_forward",x,pb)
                pair[side]=(pb,ps,pe)
            denominator=changed["plus"]-changed["minus"];A.counts["fd_parameter_pairs"]+=1
            estimate_b=(pair["plus"][0]["boundary"]-pair["minus"][0]["boundary"])/denominator
            gate="c1_seam" if b["regime_uncertain"] else "interior"
            g.close(prefix+"_boundary",estimate_b,b["boundary_jacobian"][j],settings[gate+"_atol"],settings[gate+"_rtol"])
            A.maxima["boundary_fd_error"]=max(A.maxima["boundary_fd_error"],abs(estimate_b-b["boundary_jacobian"][j]))
            rebuilt=dict(parameter=parameter,requested_step=requested,actual_parameter_minus=changed["minus"],
                actual_parameter_plus=changed["plus"],actual_denominator=denominator,fixed_state=x,c1_state_mask=c1,
                boundary_fd=estimate_b,boundary_jacobian_reference=b["boundary_jacobian"][j])
            for output,jkey in SMOOTH_J.items():
                estimate=(pair["plus"][1][output]-pair["minus"][1][output])/denominator
                target=smooth[jkey][:,j];rebuilt[output+"_fd"]=estimate;rebuilt[output+"_jacobian_reference"]=target
                A.maxima["smooth_fd_error"]=max(A.maxima["smooth_fd_error"],maximum(estimate-target))
                for is_c1,mask in ((True,c1),(False,~c1)):
                    if np.any(mask):
                        gate="c1_seam" if is_c1 else "interior"
                        g.close(prefix+"_"+output+"_"+gate,estimate[mask],target[mask],settings[gate+"_atol"],settings[gate+"_rtol"])
            if event_jac is not None:
                for output,jkey in EVENT_J.items():
                    estimate=(pair["plus"][2][output]-pair["minus"][2][output])/denominator
                    target=event_jac[jkey][:,j]
                    g.close(prefix+"_event_"+output,estimate[indices],target,settings["interior_atol"],settings["interior_rtol"])
                    rebuilt[output+"_fd_all_states"]=estimate;rebuilt[output+"_interior_jacobian_reference"]=target
                    A.maxima["event_fd_error"]=max(A.maxima["event_fd_error"],maximum(estimate[indices]-target))
            A.a.same(prefix+"/complete_saved_comparison",A.load(prefix+"_comparison"),rebuilt)
            save_arrays(A.out/"recomputed_FD"/(prefix+".npz"),{
                k:v for k,v in rebuilt.items() if isinstance(v,np.ndarray)})

def legacy_gates(A,name,p,x,b,smooth):
    A.counts["legacy_points"]+=1
    A.a.same(name+"/legacy_input_identity",A.load(name+"_legacy_input"),{"parameters":p,"fixed_state":x})
    old_b=A.load(name+"_legacy_boundary")
    A.a.same(name+"/legacy_smooth_input_identity",A.load(name+"_legacy_smooth_input"),{"fixed_state":x,"boundary_state":old_b})
    old_s=A.load(name+"_legacy_smooth")
    A.math_boundary(name+"/legacy_math_boundary",old_b,True)
    with mp.workdps(DPS):
        reference=state_reference(A.model(p,old_b),x)
        for key,jkey in SMOOTH_J.items():
            A.a.close(name+"/legacy_math/"+key,old_s[key],reference["values"][key])
            A.a.close(name+"/legacy_math/"+jkey,old_s[jkey],reference["jacobians"][key])
    tol=A.cfg["tolerances"];atol,rtol=tol["legacy_atol"],tol["legacy_rtol"]
    for key in ("lambda","q","y","boundary","renewal_denominator","boundary_jacobian"):
        A.g.close(name+"_legacy_"+key,b[key],old_b[key],atol,rtol)
    for key,jkey in SMOOTH_J.items():
        A.g.close(name+"_legacy_"+key,smooth[key],old_s[key],atol,rtol)
        A.g.close(name+"_legacy_j_"+key,smooth[jkey],old_s[jkey],atol,rtol)

def compare_metrics(A,prefix,actual,expected,atol=5e-13,rtol=5e-12):
    if isinstance(expected,dict):
        A.a.check(prefix+"/keys",isinstance(actual,dict) and set(actual)==set(expected))
        if isinstance(actual,dict):
            for key in sorted(set(actual)&set(expected)):
                compare_metrics(A,prefix+"/"+key,actual[key],expected[key],atol,rtol)
    elif isinstance(expected,list):
        A.a.check(prefix+"/length",isinstance(actual,list) and len(actual)==len(expected))
        if isinstance(actual,list):
            for i,(x,y) in enumerate(zip(actual,expected)):
                compare_metrics(A,prefix+"/"+str(i),x,y,atol,rtol)
    elif isinstance(expected,(bool,str)) or expected is None:
        A.a.check(prefix,actual==expected and type(actual) is type(expected))
    else:A.a.close(prefix,actual,expected,atol,rtol)

def main_case(A,spec):
    name=spec["id"];g=A.g;first=len(g.rows);before=dict(A.counts)
    p={key:float(value) for key,value in zip(PARAMS,spec["parameters"])}
    A.a.same(name+"/declared_case",read(A.results/(name+"/declared_case.json")),spec)
    b=A.call(name+"/boundary","boundary",p)
    x=np.asarray(A.cfg["state_rule"]["boundary_offsets"],dtype=float)+b["boundary"]
    x=np.append(x,p["reset_level"])
    A.a.same(name+"/fixed_states",A.load(name+"/fixed_states"),{"state":x,"binary64_hex":[float(v).hex() for v in x]})
    g.check(name+"_declared_branch",b["branch"]==spec["expected_branch"])
    g.check(name+"_declared_regime_band",b["regime_uncertain"]==spec["regime_uncertain"])
    if "expected_native_delta" in spec:g.check(name+"_computed_seam_delta",b["delta"]==spec["expected_native_delta"],observed=b["delta"])
    smooth=A.call(name+"/smooth","evaluate",x,b)
    event=A.call(name+"/event","event_forward",x,b)
    diag=A.call(name+"/diagnostics","diagnostics",x,b)
    indices=np.asarray(A.cfg["state_rule"]["event_interior_indices"],dtype=int)
    event_jac=None
    if b["regime_uncertain"]:
        A.call(name+"/reject_regime_active","event_jacobian",[b["boundary"]+.5],b,rejection="regime_seam_uncertainty")
        A.call(name+"/reject_regime_state_intersection","event_jacobian",[p["reset_level"]],b,rejection="regime_seam_uncertainty")
    else:
        event_jac=A.call(name+"/event_jacobian","event_jacobian",x[indices],b)
        g.check(name+"_event_active_and_inactive_covered",np.any(event_jac["active"]) and np.any(~event_jac["active"]))
        if b["branch"]=="immediate_cycle":
            reset_position=list(indices).index(x.size-1)
            g.close(name+"_cyclic_reset_count_cost_derivative",event_jac["count_parameter_jacobian"][reset_position,7],0.,A.cfg["tolerances"]["cost_identity_atol"])
        A.call(name+"/reject_state_exact","event_jacobian",[b["boundary"]],b,rejection="state_threshold_uncertainty")
        band=event["state_uncertainty_band"][A.cfg["state_rule"]["threshold_index"]]
        near=np.asarray([b["boundary"]+band/2])
        A.call(name+"/near_state_values","event_forward",near,b)
        A.call(name+"/reject_state_band","event_jacobian",near,b,rejection="state_threshold_uncertainty")
    oracle=A.oracle(name,p,x)
    point_gates(A,name,p,x,b,smooth,event,diag,oracle,event_jac,indices)
    if spec.get("compare_frozen_positive"):legacy_gates(A,name,p,x,b,smooth)
    original_x=x.tobytes()
    fd_gates(A,name,p,x,b,smooth,event_jac)
    g.check(name+"_saved_states_not_mutated",x.tobytes()==original_x)
    A.counts["main_cases_completed"]+=1
    checks=g.rows[first:];failed=[row for row in checks if not row["passed"]]
    observed=read(A.results/(name+"/summary.json"))
    expected=dict(case_id=name,passed=not failed,checks_total=len(checks),checks_failed=len(failed),
        failed_checks=failed,checks=checks,native_delta=b["delta"],native_branch=b["branch"],
        native_regime_uncertain=b["regime_uncertain"],mp_delta_sign=oracle["delta_sign"],mp_branch=oracle["branch"],
        boundary=b["boundary"],y=b["y"],renewal_denominator=b["renewal_denominator"],root_iterations=b["iterations"],
        scaled_root_residual=b["scaled_root_residual"],
        maximum_qvi_residual=float(np.max(np.abs(diag["qvi_residual"]))),
        value_matching_residual=float(diag["value_matching_residual"]),
        counts={key:A.counts[key]-before[key] for key in A.counts})
    wall=observed.pop("wall_before_case_summary_seconds")
    A.a.check(name+"/case_wall_finite",np.isfinite(wall) and wall>=0)
    compare_metrics(A,name+"/summary_reconstruction",observed,expected)
    A.case_summaries.append(dict(case=name,native_delta=b["delta"],native_branch=b["branch"],
        mp_delta=mp.nstr(oracle["delta"],100),mp_delta_sign=oracle["delta_sign"],mp_branch=oracle["branch"],
        boundary=b["boundary"],y=b["y"],D=b["renewal_denominator"],A=b["value_at_boundary"],
        state=x.tolist(),value=smooth["value"].tolist(),surplus=smooth["surplus"].tolist(),
        smooth_risk=smooth["smooth_risk"].tolist(),event_count=event["discounted_count"].tolist(),
        computed_gate_count=len(checks),scientific_failed_count=len(failed)))
    return dict(parameters=p,state=x,boundary=b,smooth=smooth,event=event,
                mp_delta_sign=oracle["delta_sign"],mp_branch=oracle["branch"])

def seam_gates(A,base):
    cfg=A.cfg;settings=cfg["seam_neighbors"];x=base["state"];p0=base["parameters"];b0=base["boundary"]
    for index,addition in enumerate(settings["additions"]):
        name=f"seam_neighbor_{index}";p=dict(p0);p[settings["parameter"]]+=addition
        b=A.call(name+"/boundary","boundary",p)
        smooth=A.call(name+"/smooth","evaluate",x,b)
        event=A.call(name+"/event","event_forward",x,b)
        diag=A.call(name+"/diagnostics","diagnostics",x,b)
        ej=A.call(name+"/event_jacobian","event_jacobian",x,b)
        oracle=A.oracle(name,p,x)
        A.g.check(name+"_regime_resolved",not b["regime_uncertain"])
        point_gates(A,name,p,x,b,smooth,event,diag,oracle,ej,list(range(x.size)))
        delta=b["delta"]-b0["delta"]
        slope=(event["discounted_count"]-base["event"]["discounted_count"])/delta
        eps,q,H=b0["epsilon"],b0["q"],p0["reset_level"]
        R=base["event"]["discounted_first_event"]
        limit=(np.where(x>H,-R/eps**3,np.where(x==H,-1/eps**3,-q/eps**3))
               if delta>0 else np.where(x>H,-R/eps**2,0.))
        expected=dict(fixed_state=x,delta_span=delta,finite_one_sided_slope=slope,
            analytic_delta_zero_limit=limit,base_physical_mp_delta_sign=base["mp_delta_sign"],
            interpretation="Limits at delta=0 with lambda,q,H fixed; not a unique event Jacobian at the binary64 base physical tuple.")
        A.a.same(name+"/saved_one_sided_count_comparison",A.load(name+"/computed_coordinate_one_sided_count"),expected)
        A.g.close(name+"_one_sided_count_limit",slope,limit,settings["count_slope_atol"],settings["count_slope_rtol"])
        save_arrays(A.out/"seam_limits"/(name+".npz"),dict(state=x,delta_span=np.asarray(delta),slope=slope,limit=limit,error=slope-limit))
        A.counts["seam_neighbors_completed"]+=1
    p=dict(p0);p["reward_center"]=float(np.nextafter(p["reward_center"],np.inf))
    b=A.call("near_regime_control/boundary","boundary",p)
    A.g.check("near_regime_control_nonzero_delta",b["delta"]!=0.,observed=b["delta"])
    A.g.check("near_regime_control_inside_declared_band",b["regime_uncertain"])
    x=np.asarray([p0["reset_level"]+.5])
    A.call("near_regime_control/values","event_forward",x,b)
    A.call("near_regime_control/reject_jacobian","event_jacobian",x,b,rejection="regime_seam_uncertainty")

def verify_archive_and_sources(A,before):
    aid=identity(A.archive)
    A.a.check("archive/exact_bytes_and_SHA",aid["bytes"]==751725 and aid["sha256"]==ARCHIVE_SHA,actual=aid)
    byname={row["file"]:row for row in before};rows=[]
    with tarfile.open(A.archive,"r:gz") as tf:
        members=tf.getmembers()
        A.a.check("archive/member_count_and_type",len(members)==1767 and len({m.name for m in members})==1767 and all(m.isfile() for m in members))
        for member in members:
            content=tf.extractfile(member).read()
            if member.name=="ORIGINAL_MEMBER_IDENTITIES.json":
                write(A.out/"archived_original_member_index.json",json.loads(content));continue
            row=dict(file=member.name,bytes=len(content),sha256=hashlib.sha256(content).hexdigest())
            rows.append(row);A.a.check("archive/member/"+member.name,row==byname.get(member.name))
    A.a.check("archive/all_1766_originals",len(before)==1766 and {r["file"] for r in rows}==set(byname))
    write(A.out/"original_archive_review.json",dict(archive=aid,members=rows))
    sf=read(A.root/"SOURCE_FREEZE.json")
    A.a.check("source/manifest_SHA",identity(A.root/"SOURCE_FREEZE.json")["sha256"]==MANIFEST)
    A.a.check("source/execution_freeze_SHA",identity(A.root/"EXECUTION_FREEZE.json")["sha256"]==EXECUTION_FREEZE)
    actual=[]
    for row in sf["files"]:
        got=identity(A.root/row["file"])
        A.a.check("source/member/"+row["file"],got==row);actual.append(got)
    A.a.same("source/original_before",read(A.results/"source_identity_before.json"),actual)
    A.a.same("source/original_after",read(A.results/"source_identity_after.json"),actual)
    A.a.same("source/protocol_used",read(A.results/"protocol_used.json"),A.cfg)
    A.a.same("source/parameter_order",A.cfg["parameter_order"],list(PARAMS))
    A.a.check("source/MP_precision",A.cfg["reference"]["decimal_precision"]==100 and A.cfg["reference"]["serialized_digits"]==100)
    A.a.check("source/no_prior_science_declared",sf["scientific_calls_before_freeze"]==0 and sf["scientific_source_imports_before_freeze"]==0 and not sf["qualification_driver_executed_before_freeze"])
    start=read(A.results/"started.json")
    A.a.check("source/start_ids",start["source_commit"]==COMMIT and start["manifest_sha256"]==MANIFEST and start["training_runs"]==0 and start["historical_positive_panel_replays"]==0)
    write(A.out/"bound_sources.json",dict(source_freeze=sf,start=start))
    if any(not row["passed"] for row in A.a.rows):
        raise RuntimeError("Original identity/source checks failed before numerical references")
    return aid

def verify_artifact_manifest(A,summary):
    manifest=read(A.results/"artifact_manifest.json")
    expected=set()
    for row in manifest["files"]:
        name=row["file"];expected.add(name);got=identity(A.results/name,name)
        A.a.check("artifact_manifest/"+name,got["bytes"]==row["bytes"] and got["sha256"]==row["sha256"])
        if "array_keys" in row:
            A.a.same("artifact_manifest/"+name+"/array_keys",sorted(A.arrays(name)),row["array_keys"])
    actual={str(p.relative_to(A.results)) for p in A.results.rglob("*") if p.is_file()}
    A.a.check("artifact_manifest/full_coverage",expected==actual-{"artifact_manifest.json","summary.json"})
    A.a.check("artifact_manifest/no_duplicate_paths",len(expected)==len(manifest["files"]))
    A.a.same("artifact_manifest/summary_identity",summary["artifact_manifest"],identity(A.results/"artifact_manifest.json"))
    all_npz={str(p.relative_to(A.results)) for p in A.results.rglob("*.npz")}
    for name in sorted(all_npz):A.arrays(name)
    A.a.check("coverage/all_790_NPZ",len(all_npz)==790 and set(A.npz)==all_npz)

def verify_original_summary_and_costs(A):
    summary=read(A.results/"summary.json")
    actual_source=[identity(A.root/row["file"]) for row in read(A.root/"SOURCE_FREEZE.json")["files"]]
    A.g.check("frozen_sources_unchanged",read(A.results/"source_identity_before.json")==actual_source==read(A.results/"source_identity_after.json"))
    for key,value in EXPECTED.items():
        A.g.check("expected_count_"+key,A.counts[key]==value,observed=A.counts[key],expected=value)
    A.a.check("original_gate_count/1187",len(A.g.rows)==1187)
    A.a.check("original_gate_names_unique",len({row["check"] for row in A.g.rows})==len(A.g.rows))
    compare_metrics(A,"original_summary/all_original_checks",summary["checks"],A.g.rows)
    failed=[row for row in A.g.rows if not row["passed"]]
    A.a.check("original_summary/counts",summary["checks_total"]==len(A.g.rows) and summary["checks_failed"]==len(failed))
    compare_metrics(A,"original_summary/failed_checks",summary["failed_checks"],failed)
    A.a.check("original_summary/passed_consistency",summary["passed"]==(not failed and not summary["exceptions"]))
    A.a.same("original_summary/explicit_call_counts",summary["counts"],A.counts)
    A.a.same("original_summary/source_before",summary["source_identity_before"],actual_source)
    A.a.same("original_summary/source_after",summary["source_identity_after"],actual_source)
    A.a.check("original_summary/identities",summary["source_commit"]==COMMIT and summary["manifest_sha256"]==MANIFEST)
    for key in ("training_runs","historical_positive_panel_replays","per_point_retries"):
        A.a.check("original_summary/no_"+key,summary[key]==0)
    A.a.check("original_summary/no_hidden_exception",summary["exceptions"]==[])
    A.a.check("rejections/nine_actual",len(A.rejections)==9)
    A.a.check("rejections/six_state_three_regime",
        sum(r["reason"]=="state_threshold_uncertainty" for r in A.rejections)==6 and
        sum(r["reason"]=="regime_seam_uncertainty" for r in A.rejections)==3)
    verify_artifact_manifest(A,summary)
    receipt=read(A.controller/"receipt.json")
    stdout=(A.controller/"stdout.txt").read_text(encoding="utf-8")
    stderr=(A.controller/"stderr.txt").read_bytes()
    lines=[line for line in stdout.splitlines() if line.strip()]
    A.a.check("execution/stdout_single_JSON",len(lines)==1)
    tail=json.loads(lines[0])
    A.a.same("execution/stdout_counts",tail["counts"],A.counts)
    for key in ("passed","checks_total","checks_failed"):
        A.a.same("execution/stdout_"+key,tail[key],summary[key])
    A.a.check("execution/clean_success",receipt["exit_code"]==0 and not receipt["timed_out"] and receipt["launch_exception"] is None and len(stderr)==0)
    A.a.check("execution/file_sizes",receipt["stdout_bytes"]==len(stdout.encode("utf-8")) and receipt["stderr_bytes"]==len(stderr))
    A.a.check("execution/source_identifiers",receipt["source_commit"]==COMMIT and receipt["execution_freeze_sha256"]==EXECUTION_FREEZE and receipt["producer_manifest_sha256"]==MANIFEST)
    expected_hash={r["file"]:r["sha256"] for r in actual_source}
    A.a.same("execution/source_before",receipt["source_before"],expected_hash)
    A.a.same("execution/source_after",receipt["source_after"],expected_hash)
    A.a.check("execution/unchanged_claims",receipt["source_identities_unchanged"] and receipt["controller_unchanged"])
    A.a.check("execution/summary_exists_claim",receipt["scientific_summary_exists"] and (A.results/"summary.json").is_file())

    phases_before=summary["phase_seconds_before_summary"]
    phases_after=tail["phase_seconds_after_summary"]
    A.a.check("costs/same_phase_names",set(phases_before)==set(phases_after))
    A.a.check("costs/nonnegative_finite",all(math.isfinite(float(v)) and v>=0 for v in phases_before.values()) and all(math.isfinite(float(v)) and v>=0 for v in phases_after.values()))
    for key in phases_before:
        A.a.check("costs/phase_monotonic/"+key,phases_after[key]>=phases_before[key])
    wb=summary["wall_before_summary_seconds"];wa=tail["wall_after_summary_seconds"]
    controller_wall=receipt["wall_seconds"]
    A.a.check("costs/nested_wall_order",0<=wb<=wa<=controller_wall and all(math.isfinite(v) for v in (wb,wa,controller_wall)))
    A.a.close("costs/unclassified_identity",summary["unclassified_before_summary_seconds"],wb-sum(phases_before.values()),2e-12,2e-12)
    A.a.check("costs/phase_sum_within_wall",sum(phases_after.values())<=wa+1e-9)
    for key in ("child_user_seconds","child_system_seconds","child_maxrss_bytes_linux"):
        A.a.check("costs/"+key,math.isfinite(receipt[key]) and receipt[key]>=0)
    A.a.check("costs/one_thread_requests",set(receipt["requested_thread_environment"].values())=={"1"})
    A.a.check("costs/limits_are_ceilings",receipt["limits"]["address_space_bytes"]==1073741824 and receipt["limits"]["cpu_seconds"]==60 and receipt["limits"]["wall_timeout_seconds"]==120)
    loaded=read(A.results/"loaded_runtime.json")
    costs=dict(original_summary_cost_scope=summary["cost_scope"],original_loaded_runtime=loaded,
        original_controller=receipt,original_stdout=tail,
        original_driver_phases_before_summary=phases_before,
        original_driver_wall_after_summary_seconds=wa,
        original_controller_wall_seconds=controller_wall,
        caution="Controller wall includes driver wall: do not add them. Thread environment requests do not prove affinity/native thread getter state. Scientific execution is original, not repeated by this audit.")
    write(A.out/"ORIGINAL_COST_REVIEW.json",costs)
    write(A.out/"ORIGINAL_REJECTIONS_REVIEW.json",A.rejections)
    write(A.out/"ORIGINAL_GATE_RECONSTRUCTION.json",A.g.rows)
    return summary,costs

def run(root,out,archive,review_manifest_sha256):
    out.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter();A=None;before=None;original_summary=None;costs=None
    exceptions=[]
    write(out/"STARTED.json",dict(schema="hcsn.two-regime.raw-review.v1",source_commit=COMMIT,
        original_archive_sha256=ARCHIVE_SHA,original_source_manifest_sha256=MANIFEST,
        review_manifest_sha256=review_manifest_sha256,python=platform.python_version(),
        numpy=np.__version__,mpmath=mp.__version__,working_decimal_precision=DPS,
        no_producer_import=True,no_producer_calls=True,no_W_calls=True,no_root_solve=True,
        requested_thread_environment={k:os.environ.get(k) for k in (
        "OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","BLIS_NUM_THREADS","VECLIB_MAXIMUM_THREADS")}))
    def retain_exception(phase):
        details=dict(phase=phase,exception_type=type(sys.exception()).__name__,reason=str(sys.exception()),traceback=traceback.format_exc())
        exceptions.append(details);write(out/"exceptions"/(str(len(exceptions))+".json"),details)
        if A is not None:A.a.check("exception/"+phase,False,**details)
    try:
        A=Audit(root,out,archive);before=A.inventory()
        write(out/"ORIGINAL_IDENTITIES_BEFORE.json",before)
        verify_archive_and_sources(A,before)
        completed={}
        for spec in A.cfg["cases"]:
            try:completed[spec["id"]]=main_case(A,spec)
            except Exception:retain_exception("main_case/"+spec["id"])
        try:seam_gates(A,completed[A.cfg["seam_neighbors"]["base_case"]])
        except Exception:retain_exception("seam_panel")
        try:original_summary,costs=verify_original_summary_and_costs(A)
        except Exception:retain_exception("original_summary_and_costs")
    except Exception:retain_exception("initialization")
    if A is not None:
        try:
            after=A.inventory();write(out/"ORIGINAL_IDENTITIES_AFTER.json",after)
            A.a.check("original_files/unchanged",before==after)
            A.a.check("original_archive/unchanged",identity(archive)["sha256"]==ARCHIVE_SHA)
        except Exception:retain_exception("original_identity_after")
        imported=[name for name in sys.modules if name in ("two_regime","hcsn_two_regime","mp_reference","hcsn_two_regime_mp","stationary_reset_qvi","qualify_two_regime")]
        A.a.check("independence/no_producer_modules_imported",not imported,unexpected_imports=imported)
        A.a.check("independence/no_scipy_imported","scipy" not in sys.modules)
        write(out/"ARRAY_IDENTITIES.json",{name:array_ids(d) for name,d in sorted(A.npz.items())})
        write(out/"INDEPENDENT_CHECKS.json",A.a.rows)
        write(out/"ORIGINAL_GATE_RECONSTRUCTION_FINAL.json",A.g.rows)
        write(out/"CASE_REVIEW.json",A.case_summaries)
    rows=A.a.rows if A is not None else []
    failed=[row for row in rows if not row["passed"]]
    gate_failed=[row for row in A.g.rows if not row["passed"]] if A is not None else []
    elapsed=time.perf_counter()-started
    result=dict(schema="hcsn.two-regime.raw-review.summary.v1",
        passed=not failed and not exceptions and not gate_failed and A is not None,
        original_source_commit=COMMIT,original_manifest_sha256=MANIFEST,
        original_archive_sha256=ARCHIVE_SHA,review_manifest_sha256=review_manifest_sha256,
        checks_total=len(rows),checks_failed=len(failed),failed_checks=failed,exceptions=exceptions,
        original_checks_reconstructed=len(A.g.rows) if A else 0,
        original_failed_checks_reconstructed=gate_failed,
        original_files_verified=len(before) if before else 0,
        npz_files_loaded=len(A.npz) if A else 0,
        explicit_calls_reconstructed=A.counts if A else None,
        physical_boundary_candidates_checked=len(A.physics) if A else 0,
        high_precision_state_references=len(A.references) if A else 0,
        actual_rejections=A.rejections if A else [],
        maxima=A.maxima if A else None,
        cases=A.case_summaries if A else [],
        original_driver_wall_after_summary_seconds=costs["original_driver_wall_after_summary_seconds"] if costs else None,
        original_controller_wall_seconds=costs["original_controller_wall_seconds"] if costs else None,
        independent_review_wall_before_summary_seconds=elapsed,
        independent_review_scope="Saved arrays only; 120-dps elementary verification at saved candidate roots, no W/root solve, no producer module or scientific panel replay.",
        limitations=["This verifies declared moderate panel, not all floating-point domain rejection paths.",
            "Native computed delta=0 and high-precision physical delta from the same binary64 tuple can differ in sign; both facts are retained.",
            "Root defining-residual bounds are not interval arithmetic certificates.",
            "Smooth value/surplus/risk are C1; the joint event Jacobian deliberately rejects regime and state guard bands.",
            "Diagnostic curvature at a numerical threshold follows the declared native action-side convention; curvature is not C1.",
            "No long-run rate, training, classification, generalization or GPU advantage is measured."])
    write(out/"summary.json",result)
    print(json.dumps(dict(passed=result["passed"],checks_total=len(rows),checks_failed=len(failed),
        original_checks_reconstructed=result["original_checks_reconstructed"],exceptions=len(exceptions),
        independent_review_wall_after_summary_seconds=time.perf_counter()-started),allow_nan=False))
    return 0 if result["passed"] else 1

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--review-manifest-sha256",required=True)
    args=parser.parse_args()
    raise SystemExit(run(args.root.resolve(),args.output.resolve(),args.archive.resolve(),args.review_manifest_sha256))

