"""Analytic fixed-time collocation adjoint; independent qualification, no training."""
import argparse
import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path
import numpy as np
import scipy
from scipy.optimize import root
from coupled_renewal import _age_rule, affine_flux, boundary_at, history_rhs
from coupled_renewal import solve as original_solve

PARENT_BLOB = "50293bb0f14a134bb961617a7bedf84ccbce6df7"
PARAMETERS = ("input_offset", "boundary_weight", "flux_weight")
PROTOCOL = {
 "schema": "hcsn.coupled-implicit-adjoint.qualification.v1",
 "scope": "FP64 finite-grid fixed-delay adjoint for three controller parameters; no training or density/diffusion/delay gradient.",
 "grids": [16,32], "gauss_order":24,
 "central_difference_steps":[1e-5,5e-6], "state_jacobian_step":1e-6,
 "node_residual_limit":2e-11, "parent_state_difference_limit":2e-9,
 "gradient_absolute_tolerance":2e-7, "gradient_relative_tolerance":2e-5,
 "matrix_absolute_tolerance":5e-7, "matrix_relative_tolerance":5e-6,
 "adjoint_dot_absolute_tolerance":2e-10,
 "linear_system_normalized_residual_limit":1e-11,
 "nontrivial_input_gradient_minimum":1e-6,
 "nonzero_offset_gain_gradient_minimum":1e-8,
 "cases":[
  {"name":"positive_flux_feedback","x0":.45,"xr":.32,"sigma":.65,
   "delay":.37,"horizon":1.6,"drift":.12,"target_speed":.17,
   "speed_limit":.35,"b0":.1,"boundary_weight":.2,"flux_weight":.16,
   "boundary_scale":.8,"input_offset":0.0},
  {"name":"negative_flux_feedback","x0":.35,"xr":.5,"sigma":.5,
   "delay":.29,"horizon":1.2,"drift":.04,"target_speed":-.08,
   "speed_limit":.3,"b0":-.05,"boundary_weight":.15,"flux_weight":-.2,
   "boundary_scale":.7,"input_offset":0.0},
  {"name":"positive_feedback_offset","x0":.45,"xr":.32,"sigma":.65,
   "delay":.37,"horizon":1.6,"drift":.12,"target_speed":.17,
   "speed_limit":.35,"b0":.1,"boundary_weight":.2,"flux_weight":.16,
   "boundary_scale":.8,"input_offset":.03},
  {"name":"negative_feedback_offset","x0":.35,"xr":.5,"sigma":.5,
   "delay":.29,"horizon":1.2,"drift":.04,"target_speed":-.08,
   "speed_limit":.3,"b0":-.05,"boundary_weight":.15,"flux_weight":-.2,
   "boundary_scale":.7,"input_offset":.03}],
 "limits":[
  "Derivative of this fixed Gauss collocation map, not automatically of the continuous PDE.",
  "Time knots, delay, drift, diffusion, reset gap and initial distance are fixed.",
  "Manufactured forcing is differentiated when feedback gains change.",
  "Two nonzero-offset working points qualify nontrivial feedback-gain gradients.",
  "Parent-solver parity is checked only at the two zero-offset working points.",
  "State finite difference checks one fixed directional JVP, not every Jacobian column.",
  "No terminal density cusp or clipping is differentiated.",
  "Finite checks do not prove uniform conditioning or training advantage."]
}

def boundary_matrix(points, knots):
    """Exact nodal-velocity Jacobian of integrated linear interpolation."""
    points=np.atleast_1d(np.asarray(points,dtype=float))
    matrix=np.zeros((len(points),len(knots)))
    for i,width in enumerate(np.diff(knots)):
        q=np.clip(points-knots[i],0.,width)
        rising=q*q/(2*width)
        matrix[:,i]+=q-rising
        matrix[:,i+1]+=rising
    return matrix

def interpolation_adjoint(points, coefficients, knots):
    index=np.clip(np.searchsorted(knots,points,side="right")-1,0,len(knots)-2)
    fraction=(points-knots[index])/(knots[index+1]-knots[index])
    answer=np.bincount(index,weights=coefficients*(1-fraction),minlength=len(knots))
    answer+=np.bincount(index+1,weights=coefficients*fraction,minlength=len(knots))
    return answer

def history_jacobian(t,knots,flux,velocity,p,order=24):
    """Analytic full nodal Jacobian of the unchanged parent quadrature."""
    gj,gw=np.zeros(len(knots)),np.zeros(len(knots))
    if t<=0: return gj,gw
    sigma,mu=p["sigma"],p["drift"]
    c=1/(sigma*math.sqrt(2*math.pi))
    terminal=float(boundary_at(t,knots,velocity,p["b0"]))
    bt=boundary_matrix([t],knots)[0]
    distance=p["x0"]-(terminal-p["b0"]-mu*t)
    exponential=math.exp(-distance*distance/(2*sigma*sigma*t))
    gw-=c/(t*math.sqrt(t))*exponential*(1-distance*distance/(sigma*sigma*t))*bt
    cuts=np.unique(np.r_[0.,knots[(knots>0)&(knots<t)],t])
    u,weights=_age_rule(t,cuts,order)
    age,s=u*u,t-u*u
    displacement=terminal-boundary_at(s,knots,velocity,p["b0"])-mu*age
    exponential=np.exp(-displacement**2/(2*sigma*sigma*age))
    js=np.interp(s,knots,flux)
    gj+=interpolation_adjoint(s,weights*2*c*displacement/age*exponential,knots)
    coef=weights*2*c/age*exponential*(1-displacement**2/(sigma*sigma*age))*js
    # Subtract basis functions before summation to reduce cancellation.
    gw+=coef@(bt[None,:]-boundary_matrix(s,knots))
    limit=t-p["delay"]
    if limit>0:
        shifted=knots-p["delay"]
        cuts=np.unique(np.r_[0.,knots[(knots>0)&(knots<limit)],
                               shifted[(shifted>0)&(shifted<limit)],limit])
        u,weights=_age_rule(limit,cuts,order)
        age,s=u*u,limit-u*u
        displacement=terminal-boundary_at(s+p["delay"],knots,velocity,p["b0"])-mu*age
        distance=p["xr"]-displacement
        exponential=np.exp(-distance**2/(2*sigma*sigma*age))
        js=np.interp(s,knots,flux)
        gj+=interpolation_adjoint(s,weights*2*c*distance/age*exponential,knots)
        coef=weights*2*c/age*exponential*(1-distance**2/(sigma*sigma*age))*js
        gw+=coef@(boundary_matrix(s+p["delay"],knots)-bt[None,:])
    return gj,gw

def control(t,b,j,p):
    if j<=-.5:
        raise ArithmeticError("Controller trial outside j > -0.5")
    exact_b=p["b0"]+p["target_speed"]*t
    exact_j=float(affine_flux(np.asarray(t),p))
    ab,eb=math.tanh(b/p["boundary_scale"]),math.tanh(exact_b/p["boundary_scale"])
    aj,ej=j/(1+j),exact_j/(1+exact_j)
    drive=(math.atanh(p["target_speed"]/p["speed_limit"])
           +p["boundary_weight"]*(ab-eb)+p["flux_weight"]*(aj-ej)+p["input_offset"])
    u=math.tanh(drive)
    scale=p["speed_limit"]*(1-u*u)
    db=scale*p["boundary_weight"]*(1-ab*ab)/p["boundary_scale"]
    dj=scale*p["flux_weight"]/(1+j)**2
    dp=scale*np.array([1.,ab-eb,aj-ej])
    return p["speed_limit"]*u,db,dj,dp

class PrimalFailure(ArithmeticError):
    def __init__(self,message,times,j,w,records):
        super().__init__(message)
        self.arrays={"times":times.copy(),"flux":j.copy(),"velocity":w.copy()}
        self.records=records.copy()

def solve(p,intervals):
    times=np.linspace(0.,p["horizon"],intervals+1)
    j,w=np.zeros(intervals+1),np.zeros(intervals+1)
    w[0]=control(0.,p["b0"],0.,p)[0]
    records=[]
    for n in range(1,intervals+1):
        knots=times[:n+1]
        bt=boundary_matrix([times[n]],knots)[0]
        def residual(values):
            j[n],w[n]=values
            b=p["b0"]+float(bt@w[:n+1])
            return np.array([
              j[n]-history_rhs(times[n],knots,j[:n+1],w[:n+1],p,PROTOCOL["gauss_order"]),
              w[n]-control(times[n],b,j[n],p)[0]])
        def jacobian(values):
            j[n],w[n]=values
            hj,hw=history_jacobian(times[n],knots,j[:n+1],w[:n+1],p,PROTOCOL["gauss_order"])
            b=p["b0"]+float(bt@w[:n+1])
            _,db,dj,_=control(times[n],b,j[n],p)
            return np.array([[1-hj[n],-hw[n]],[-dj,1-db*bt[n]]])
        try:
            answer=root(residual,[j[n-1],w[n-1]],jac=jacobian,method="hybr",
                        options={"xtol":1e-11})
            defect=residual(answer.x)
            valid=(np.isfinite(answer.x).all()
              and np.max(abs(defect))<=PROTOCOL["node_residual_limit"]
              and j[n]>=-1e-12 and abs(w[n])<=p["speed_limit"]+1e-12)
            records.append({"n":n,"solver_success_flag":bool(answer.success),
              "function_calls":int(answer.nfev),"jacobian_calls":int(answer.njev),
              "residual":defect.tolist(),"accepted":bool(valid)})
            if not valid: raise ArithmeticError("Node residual/domain gate failed")
        except Exception as exc:
            raise PrimalFailure(str(exc),times,j,w,records) from exc
    return times,j,w,records

def residual_and_jacobian(times,j,w,p):
    size=len(times)
    residual=np.zeros(2*size)
    matrix=np.zeros((2*size,2*size))
    params=np.zeros((2*size,len(PARAMETERS)))
    for n,t in enumerate(times):
        knots=times[:n+1]
        bt=boundary_matrix([t],knots)[0]
        b=p["b0"]+float(bt@w[:n+1])
        val,db,dj,dp=control(t,b,j[n],p)
        residual[2*n]=(j[n] if n==0 else
          j[n]-history_rhs(t,knots,j[:n+1],w[:n+1],p,PROTOCOL["gauss_order"]))
        residual[2*n+1]=w[n]-val
        if n:
            hj,hw=history_jacobian(t,knots,j[:n+1],w[:n+1],p,PROTOCOL["gauss_order"])
            matrix[2*n,:2*n+2:2]=-hj
            matrix[2*n,1:2*n+2:2]=-hw
        matrix[2*n,2*n]+=1.
        matrix[2*n+1,1:2*n+2:2]=-db*bt
        matrix[2*n+1,2*n]=-dj
        matrix[2*n+1,2*n+1]+=1.
        params[2*n+1]=-dp
    return residual,matrix,params

def observable(times,j,w,p):
    weights=np.zeros(len(times))
    widths=np.diff(times)
    weights[:-1]+=widths/2
    weights[1:]+=widths/2
    bt=boundary_matrix([times[-1]],times)[0]
    terminal=p["b0"]+float(bt@w)
    loss=.5*float(weights@(j*j))+.1*float(weights@(w*w))+.5*terminal*terminal
    gradient=np.empty(2*len(times))
    gradient[::2]=weights*j
    gradient[1::2]=.2*weights*w+terminal*bt
    return loss,gradient

def json_dump(path,value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,indent=2,ensure_ascii=False,allow_nan=False)
        stream.write("\n")

def raw_arrays(path,arrays):
    with path.open("xb") as stream:
        np.savez_compressed(stream,**arrays)

def identity(path):
    data=path.read_bytes()
    return {"name":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}

def stored_solve(p,n,folder,label,parent=False):
    started=time.perf_counter()
    try:
        values=(original_solve(p,n,PROTOCOL["gauss_order"]) if parent else solve(p,n))
    except PrimalFailure as exc:
        raw_arrays(folder/(label+".partial.npz"),exc.arrays)
        json_dump(folder/(label+".failure.json"),
          {"parameters":p,"intervals":n,"message":str(exc),"nodes":exc.records,
           "elapsed_seconds":time.perf_counter()-started})
        raise
    times,j,w,nodes=values
    raw_arrays(folder/(label+".npz"),{"times":times,"flux":j,"velocity":w})
    json_dump(folder/(label+".json"),{"parameters":p,"intervals":n,"nodes":nodes,
              "parent_solver":parent,"elapsed_seconds":time.perf_counter()-started})
    return times,j,w

def qualify_case(p,n,folder):
    tag=p["name"]+"_n"+str(n)
    times,j,w=stored_solve(p,n,folder,tag+"_base")
    parent_difference=None
    parent_times_match=True
    parent_arrays={}
    if p["input_offset"]==0.:
        pt,pj,pw=stored_solve(p,n,folder,tag+"_parent",parent=True)
        parent_difference=float(max(np.max(abs(j-pj)),np.max(abs(w-pw))))
        parent_times_match=bool(np.array_equal(times,pt))
        parent_arrays={"parent_times":pt,"parent_flux":pj,"parent_velocity":pw}
    residual,matrix,param_matrix=residual_and_jacobian(times,j,w,p)
    loss,loss_gradient=observable(times,j,w,p)
    sensitivity=np.linalg.solve(matrix,-param_matrix)
    adjoint=np.linalg.solve(matrix.T,loss_gradient)
    gradient=-param_matrix.T@adjoint
    forward_gradient=loss_gradient@sensitivity
    dot_error=float(np.max(abs(gradient-forward_gradient)))
    forward_linear_residual=matrix@sensitivity+param_matrix
    adjoint_linear_residual=matrix.T@adjoint-loss_gradient
    forward_scale=max(1.,float(np.linalg.norm(matrix,np.inf)
        *np.linalg.norm(sensitivity,np.inf)+np.linalg.norm(param_matrix,np.inf)))
    adjoint_scale=max(1.,float(np.linalg.norm(matrix.T,np.inf)
        *np.linalg.norm(adjoint,np.inf)+np.linalg.norm(loss_gradient,np.inf)))
    forward_normalized=float(np.linalg.norm(forward_linear_residual,np.inf)/forward_scale)
    adjoint_normalized=float(np.linalg.norm(adjoint_linear_residual,np.inf)/adjoint_scale)
    direction=np.sin(np.arange(len(loss_gradient))+1.)
    direction/=np.linalg.norm(direction)
    step=PROTOCOL["state_jacobian_step"]
    plus=residual_and_jacobian(times,j+step*direction[::2],w+step*direction[1::2],p)[0]
    minus=residual_and_jacobian(times,j-step*direction[::2],w-step*direction[1::2],p)[0]
    finite_state=(plus-minus)/(2*step)
    exact_state=matrix@direction
    matrix_error=float(np.max(abs(finite_state-exact_state)))
    matrix_scale=float(np.max(abs(exact_state)))
    parameter_checks=[]
    parameter_fd=np.zeros_like(param_matrix)
    for k,name in enumerate(PARAMETERS):
        pp,pm=dict(p),dict(p)
        pp[name]+=step
        pm[name]-=step
        direct_fd=(residual_and_jacobian(times,j,w,pp)[0]
                   -residual_and_jacobian(times,j,w,pm)[0])/(2*step)
        parameter_fd[:,k]=direct_fd
        parameter_checks.append(float(np.max(abs(direct_fd-param_matrix[:,k]))))
    arrays={"times":times,"flux":j,"velocity":w,**parent_arrays,
      "residual":residual,"state_jacobian":matrix,"parameter_jacobian":param_matrix,
      "finite_parameter_jacobian":parameter_fd,
      "loss_gradient":loss_gradient,"sensitivity":sensitivity,"adjoint":adjoint,
      "analytic_gradient":gradient,"forward_gradient":forward_gradient,
      "forward_linear_residual":forward_linear_residual,
      "adjoint_linear_residual":adjoint_linear_residual,
      "state_direction":direction,"finite_state_direction":finite_state,
      "analytic_state_direction":exact_state}
    # Persist the base derivative evidence before potentially failing perturbed solves.
    raw_arrays(folder/(tag+"_adjoint.npz"),arrays)
    records=[]
    for k,name in enumerate(PARAMETERS):
        for hi,h in enumerate(PROTOCOL["central_difference_steps"]):
            pair=[]
            for sign in (1.,-1.):
                varied=dict(p)
                varied[name]+=sign*h
                suffix="_"+name+"_h"+str(hi)+("_plus" if sign>0 else "_minus")
                tt,jj,ww=stored_solve(varied,n,folder,tag+suffix)
                pair.append(observable(tt,jj,ww,varied)[0])
            finite=(pair[0]-pair[1])/(2*h)
            error=abs(finite-float(gradient[k]))
            limit=(PROTOCOL["gradient_absolute_tolerance"]
                   +PROTOCOL["gradient_relative_tolerance"]*abs(float(gradient[k])))
            record={"parameter":name,"step":h,"loss_plus":pair[0],
              "loss_minus":pair[1],"finite_difference":finite,
              "analytic_gradient":float(gradient[k]),"absolute_error":error,
              "allowed_error":limit,"passed":bool(error<=limit)}
            records.append(record)
            json_dump(folder/(tag+"_"+name+"_h"+str(hi)+"_comparison.json"),record)
    matrix_limit=(PROTOCOL["matrix_absolute_tolerance"]
                  +PROTOCOL["matrix_relative_tolerance"]*matrix_scale)
    parameter_limit=PROTOCOL["matrix_absolute_tolerance"]
    parent_passed=(parent_difference is None or
      parent_difference<=PROTOCOL["parent_state_difference_limit"])
    nontrivial_input=bool(abs(gradient[0])>=PROTOCOL["nontrivial_input_gradient_minimum"])
    nontrivial_gains=bool(p["input_offset"]==0. or
      np.all(abs(gradient[1:])>=PROTOCOL["nonzero_offset_gain_gradient_minimum"]))
    passed=bool(parent_passed and parent_times_match
        and np.max(abs(residual))<=PROTOCOL["node_residual_limit"]
        and dot_error<=PROTOCOL["adjoint_dot_absolute_tolerance"]
        and forward_normalized<=PROTOCOL["linear_system_normalized_residual_limit"]
        and adjoint_normalized<=PROTOCOL["linear_system_normalized_residual_limit"]
        and nontrivial_input and nontrivial_gains
        and matrix_error<=matrix_limit
        and max(parameter_checks)<=parameter_limit
        and all(row["passed"] for row in records))
    row={"parameters":p,"intervals":n,"loss":loss,
      "parent_parity_applies":p["input_offset"]==0.,
      "parent_state_difference":parent_difference,"parent_times_match":parent_times_match,
      "state_jacobian_condition":float(np.linalg.cond(matrix)),
      "state_jacobian_directional_fd_error":matrix_error,
      "state_jacobian_directional_fd_limit":matrix_limit,
      "parameter_jacobian_fd_errors":parameter_checks,
      "forward_linear_normalized_residual":forward_normalized,
      "adjoint_linear_normalized_residual":adjoint_normalized,
      "nontrivial_input_gradient":nontrivial_input,
      "nontrivial_nonzero_offset_gains":nontrivial_gains,
      "forward_reverse_dot_error":dot_error,"gradient":gradient.tolist(),
      "finite_difference_checks":records,"passed":passed}
    json_dump(folder/(tag+"_summary.json"),row)
    return row

def run(output,expected_self_blob):
    here=Path(__file__).resolve()
    source_before=[identity(here),identity(here.with_name("coupled_renewal.py"))]
    if source_before[0]["git_blob"]!=expected_self_blob:
        raise ValueError("Self source differs from published frozen Git blob")
    if source_before[1]["git_blob"]!=PARENT_BLOB:
        raise ValueError("Parent source differs from original published solver")
    output.mkdir(parents=True,exist_ok=False)
    started=time.perf_counter()
    json_dump(output/"execution_start.json",
      {"schema":"hcsn.coupled-implicit-adjoint.execution.v1",
       "source_identities":source_before,"python":platform.python_version(),
       "numpy":np.__version__,"scipy":scipy.__version__,
       "scientific_execution":True,"training":False,"device":"remote-cpu-fp64"})
    json_dump(output/"protocol.json",PROTOCOL)
    cases,failures=[],[]
    for p in PROTOCOL["cases"]:
        for n in PROTOCOL["grids"]:
            try:
                cases.append(qualify_case(p,n,output))
            except Exception as exc:
                failure={"case":p["name"],"intervals":n,
                         "type":type(exc).__name__,"message":str(exc)}
                failures.append(failure)
                json_dump(output/(p["name"]+"_n"+str(n)+"_failure.json"),failure)
    source_after=[identity(here),identity(here.with_name("coupled_renewal.py"))]
    unchanged=source_after==source_before
    files=[identity(path) for path in sorted(output.iterdir()) if path.is_file()]
    summary={"status":"complete" if not failures else "completed_with_failures",
             "passed":bool(not failures and len(cases)==len(PROTOCOL["cases"])*len(PROTOCOL["grids"]) and unchanged
                           and all(row["passed"] for row in cases)),
             "cases":cases,"failures":failures,"sources_unchanged":unchanged,
             "files":files,"elapsed_before_summary_seconds":time.perf_counter()-started,
             "scope":PROTOCOL["scope"],"limitations":PROTOCOL["limits"]}
    json_dump(output/"summary.json",summary)
    print(json.dumps({"status":summary["status"],"passed":summary["passed"],
      "cases":[{"case":c["parameters"]["name"],"intervals":c["intervals"],
                "gradient":c["gradient"],"passed":c["passed"]} for c in cases],
      "failures":failures,"elapsed_before_summary_seconds":summary["elapsed_before_summary_seconds"]},
      ensure_ascii=False,allow_nan=False))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--expected-self-blob",required=True)
    args=parser.parse_args()
    run(args.output.resolve(),args.expected_self_blob)
