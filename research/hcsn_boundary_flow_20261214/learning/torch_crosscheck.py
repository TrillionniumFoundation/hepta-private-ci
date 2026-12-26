"""Standalone FP64 Torch qualification of the confined margin network.

Uses its own Chebyshev/power recurrence, transport term and SSPRK3 graph.
Does not import confinement.py or its numerical derivative implementation.
Run CPU/CUDA only in the authorized execution job. CUDA is never silently
substituted. Timings describe forward/backward evaluation, not model training.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import time

import numpy as np

os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG",":4096:8")

try:
    import torch
    TORCH_ERROR=None
except Exception as exc:
    torch=None
    TORCH_ERROR=str(exc)


HERE=Path(__file__).resolve().parent
TABLE_SHA="917aa1e199f80caffe3a8039bcae8d7791b56b7eaead58e237951b1e9923fcd8"
MAX_STEP=1/128


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition,message):
    if not bool(condition):
        raise ValueError(message)


class TorchFlow:
    def __init__(self,table,graph,device):
        require(digest(table)==TABLE_SHA,"frozen table identity")
        doc=json.loads(Path(table).read_text())
        require(doc["coefficient_shape"]==[7,64],"table coefficient shape")
        self.device=torch.device(device)
        if self.device.type=="cuda":
            require(torch.cuda.is_available(),"CUDA requested but unavailable")
            index=self.device.index if self.device.index is not None else torch.cuda.current_device()
            self.device=torch.device("cuda",index)
        self.matrix=torch.tensor(doc["chebyshev_coefficients"],dtype=torch.float64,device=self.device)
        self.graph=torch.tensor(graph,dtype=torch.float64,device=self.device)
        require(self.graph.ndim==2 and self.graph.shape[0]==self.graph.shape[1] and self.graph.numel()>0,"graph shape")
        require(torch.isfinite(self.graph).all().item() and (self.graph.abs().sum(-1)<=1).all().item(),"graph row contract")
        self.cells=self.graph.shape[0]
        self.mid,self.half,self.scale=[doc[k] for k in ("liquidity_mid","liquidity_half","state_scale")]
        self.ell_bounds=doc["liquidity_bounds"]
        self.rhs_calls,self.state_checks=0,0

    def tensor(self,value,gradient=False):
        return torch.tensor(value,dtype=torch.float64,device=self.device,requires_grad=gradient)

    def validate_state(self,state):
        require(state.dtype==torch.float64 and state.device==self.device,"state dtype/device")
        require(state.ndim>=1 and state.shape[-1]==3*self.cells and state.numel()>0,"state shape")
        require(torch.isfinite(state).all().item(),"nonfinite state")
        x,h,z=state[...,0::3],state[...,1::3],state[...,2::3]
        require(((x>=-1)&(x<=.3)&(h>=0)&(h<=1.62)&(z>=-2)&(z<=.6)).all().item(),"state outside invariant rectangle")
        self.state_checks+=1

    def validate(self,state,theta,drive):
        self.validate_state(state)
        require(theta.dtype==torch.float64 and theta.device==self.device,"theta dtype/device")
        require(tuple(theta.shape)==(3,) or tuple(theta.shape)==tuple(state.shape[:-1])+(3,),"theta batch shape")
        require(torch.isfinite(theta).all().item(),"nonfinite theta")
        w,eta,amp=theta.unbind(-1)
        require(((w.abs()<=.5)&(eta>=.3)&(eta<=1.2)&(amp.abs()<=.00049)).all().item(),"theta domain")
        require(drive.dtype==torch.float64 and drive.device==self.device,"drive dtype/device")
        require(tuple(drive.shape) in [(),(self.cells,),tuple(state.shape[:-1])+(self.cells,)],"drive shape")
        require(torch.isfinite(drive).all().item() and (drive.abs()<=.05).all().item(),"drive domain")

    def condition(self,z,theta):
        tangent=torch.tanh(z)
        amplitude=theta[...,2].unsqueeze(-1)
        ell=self.mid+amplitude*tangent
        require(((ell>=self.ell_bounds[0])&(ell<=self.ell_bounds[1])).all().item(),"liquidity domain")
        t=(ell-self.mid)/self.half
        terms=[torch.ones_like(t),t]
        deriv=[torch.zeros_like(t),torch.ones_like(t)]
        for _ in range(2,7):
            terms.append(2*t*terms[-1]-terms[-2])
            deriv.append(2*terms[-2]+2*t*deriv[-1]-deriv[-2])
        coeff=torch.stack(terms,-1)@self.matrix
        beta_ell=(torch.stack(deriv,-1)@self.matrix[:,0])/self.half
        beta_z=beta_ell*amplitude*(1-tangent.square())
        require(torch.isfinite(coeff).all().item() and torch.isfinite(beta_z).all().item(),"nonfinite conditioning")
        return coeff,beta_z

    def channels(self,coeff,x):
        positive=torch.where(x>0,x,torch.zeros_like(x))
        u=positive/self.scale
        p,q=coeff[...,2:33],coeff[...,33:64]
        pv,qv=p[...,-1],q[...,-1]
        for k in range(29,-1,-1):
            pv,qv=pv*u+p[...,k],qv*u+q[...,k]
        rho=coeff[...,1]
        call=positive.square()*pv
        risk_positive=1-rho-rho*positive+positive.square()*qv
        risk=torch.where(x>0,risk_positive,1-rho*torch.exp(x))
        require(torch.isfinite(call).all().item() and torch.isfinite(risk).all().item(),"nonfinite channels")
        return coeff[...,0],call,risk

    @staticmethod
    def transition(t):
        return torch.where(t<=0,torch.zeros_like(t),
                           torch.where(t>=1,torch.ones_like(t),t.square()*(3-2*t)))

    def rhs(self,state,theta,drive):
        self.validate(state,theta,drive)
        x,h,z=state[...,0::3],state[...,1::3],state[...,2::3]
        coeff,bz=self.condition(z,theta)
        b,call,risk=self.channels(coeff,x)
        incoming=drive+theta[...,0].unsqueeze(-1)*(b@self.graph.T)/.001
        fa=-(1+.25*call/(1+call))*(x-.05)-1.62*risk+h+incoming
        dh=.03*(1.62*risk-h)
        dz=theta[...,1].unsqueeze(-1)*(2*x-z)
        restoring=4*(self.transition((-.12-x)/(-.12-(-1.)))-self.transition((x-.2)/(.3-.2)))
        dx=fa-bz*dz+restoring
        result=torch.stack((dx,dh,dz),-1).reshape(state.shape)
        require(torch.isfinite(result).all().item(),"nonfinite RHS")
        self.rhs_calls+=1
        return result

    def step(self,state,theta,drive,dt):
        require(np.isfinite(dt) and 0<dt<=MAX_STEP,"SSPRK3 step domain")
        first=state+dt*self.rhs(state,theta,drive)
        second=.75*state+.25*(first+dt*self.rhs(first,theta,drive))
        result=state/3+(2/3)*(second+dt*self.rhs(second,theta,drive))
        self.validate_state(result)
        return result

    def loss(self,state,theta):
        self.validate_state(state)
        b=self.condition(state[...,2::3],theta)[0][...,0]
        absolute=torch.stack((state[...,0::3]+b,state[...,1::3],state[...,2::3]),-1).reshape(state.shape)
        target=self.tensor([0.,.1,0.]*self.cells)
        weights=self.tensor([1.,.3,.2]*self.cells)
        result=.5*(weights*(absolute-target).square()).sum(-1).mean()
        require(torch.isfinite(result).item(),"nonfinite loss")
        return result


def compare(actual,expected,tolerance):
    actual,expected=np.asarray(actual),np.asarray(expected)
    require(actual.shape==expected.shape,"oracle shape mismatch")
    require(np.isfinite(actual).all() and np.isfinite(expected).all(),"nonfinite comparison")
    difference=np.abs(actual-expected)
    allowed=tolerance["absolute"]+tolerance["relative"]*np.abs(expected)
    return {"passed":bool((difference<=allowed).all()),"max_absolute_error":float(difference.max()),
            "max_scaled_error":float((difference/(1+np.abs(expected))).max()),
            "max_budget_fraction":float((difference/allowed).max())}


def synchronize(device):
    if device.type=="cuda":
        torch.cuda.synchronize(device)


def execute(flow,initial,parameters,drive,steps,dt):
    rhs_start,checks_start=flow.rhs_calls,flow.state_checks
    synchronize(flow.device)
    start=time.perf_counter()
    y0,theta=flow.tensor(initial,True),flow.tensor(parameters,True)
    external=flow.tensor(drive)
    y=y0
    for _ in range(steps):
        y=flow.step(y,theta,external,dt)
    loss=flow.loss(y,theta)
    gtheta,gstate=torch.autograd.grad(loss,(theta,y0))
    require(torch.isfinite(gtheta).all().item() and torch.isfinite(gstate).all().item(),"nonfinite gradients")
    synchronize(flow.device)
    seconds=time.perf_counter()-start
    return {"final_state":y.detach().cpu().numpy().tolist(),"mean_terminal_loss":float(loss.detach().cpu()),
            "theta_gradient":gtheta.detach().cpu().numpy().tolist(),
            "initial_state_gradient":gstate.detach().cpu().numpy().tolist(),
            "forward_backward_seconds":seconds,"rhs_calls":flow.rhs_calls-rhs_start,
            "strict_state_checks":flow.state_checks-checks_start,"gradients_finite":True}


def run(args):
    require(torch is not None,"Torch unavailable: "+str(TORCH_ERROR))
    cases=json.loads(args.cases.read_text())
    require(cases["schema"]=="hcsn-torch-crosscheck-cases-v1","case schema")
    require(cases["source_sha256"]["table"]==TABLE_SHA,"case table identity")
    require(cases["frozen_before_torch_execution"] is True,"case chronology marker")
    require(cases["dt"]==MAX_STEP,"frozen step")
    if args.device=="cuda":
        require(torch.cuda.is_available(),"CUDA requested but unavailable; no fallback executed")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    start=time.perf_counter()
    flow=TorchFlow(args.table,cases["graph"],args.device)
    synchronize(flow.device)
    setup_seconds=time.perf_counter()-start
    runtime={"python":platform.python_version(),"numpy":np.__version__,"torch":torch.__version__,
             "torch_cuda_build":torch.version.cuda,"device":str(flow.device),"dtype":"float64",
             "num_threads":torch.get_num_threads(),"deterministic_algorithms":True,
             "cublas_workspace_config":os.environ.get("CUBLAS_WORKSPACE_CONFIG")}
    if flow.device.type=="cuda":
        properties=torch.cuda.get_device_properties(flow.device)
        runtime.update(gpu_name=properties.name,gpu_total_memory=properties.total_memory,
                       compute_capability=[properties.major,properties.minor])
    sources={"script":digest(__file__),"table":digest(args.table),"frozen_cases":digest(args.cases)}
    default_progress=Path.cwd()/("confined_flow_crosscheck."+args.device+".progress.jsonl")
    progress=Path(getattr(args,"progress",None) or default_progress)
    with progress.open("x") as stream:
        stream.write("")
    def checkpoint(event,content):
        record={"schema":"hcsn-torch-crosscheck-progress-v1","event":event,
                "device":str(flow.device),"content":content}
        with progress.open("a") as stream:
            stream.write(json.dumps(record,allow_nan=False)+"\n")
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"checkpoint":event,"device":str(flow.device),
                          "name":content.get("name"),"passed":content.get("passed"),
                          "seconds":content.get("forward_backward_seconds")}),flush=True)
    checkpoint("setup",{"runtime":runtime,"source_sha256":sources,"setup_seconds":setup_seconds})
    results=[]
    for case in cases["cases"]:
        actual=execute(flow,case["initial_state"],case["theta"],case.get("drive",0.),case["steps"],cases["dt"])
        expected=case["expected"]
        comparisons={"state":compare(actual["final_state"],expected["final_state"],cases["tolerances"]["state"]),
                     "loss":compare(actual["mean_terminal_loss"],expected["mean_terminal_loss"],cases["tolerances"]["loss"]),
                     "theta_gradient":compare(actual["theta_gradient"],expected["theta_gradient"],cases["tolerances"]["gradient"]),
                     "initial_state_gradient":compare(actual["initial_state_gradient"],expected["initial_state_gradient"],cases["tolerances"]["gradient"])}
        results.append({"name":case["name"],"steps":case["steps"],"actual":actual,"comparisons":comparisons,
                        "passed":all(v["passed"] for v in comparisons.values())})
        checkpoint("case",results[-1])
    protocol=cases["benchmark"]
    cycle=protocol["initial_cycle"]
    initial=[cycle[i%len(cycle)] for i in range(protocol["batch_size"])]
    for _ in range(protocol["warmup"]):
        execute(flow,initial,protocol["theta"],protocol["drive"],protocol["steps"],cases["dt"])
    checkpoint("warmup",{"repeats":protocol["warmup"]})
    if flow.device.type=="cuda":
        torch.cuda.reset_peak_memory_stats(flow.device)
        memory_baseline=torch.cuda.memory_allocated(flow.device)
    else:
        memory_baseline=None
    measured=[]
    for index in range(protocol["repeats"]):
        measured.append(execute(flow,initial,protocol["theta"],protocol["drive"],protocol["steps"],cases["dt"]))
        checkpoint("benchmark",{"repeat":index,**measured[-1]})
    times=[r["forward_backward_seconds"] for r in measured]
    return {"schema":"hcsn-torch-crosscheck-result-v1","status":"pass" if all(r["passed"] for r in results) else "fail",
        "runtime":runtime,"setup_seconds":setup_seconds,"cases":results,"passed_cases":sum(r["passed"] for r in results),
        "total_cases":len(results),"uses_backpropagation":True,"optimizer_updates":0,
        "scope":"finite derivative and execution qualification; no training quality, event-count, energy, or comparative training-speed result",
        "benchmark":{"protocol":protocol,"seconds":times,"median_seconds":statistics.median(times),
                     "min_seconds":min(times),"max_seconds":max(times),
                     "losses":[r["mean_terminal_loss"] for r in measured],
                     "theta_gradients":[r["theta_gradient"] for r in measured],
                     "all_gradients_finite":all(r["gradients_finite"] for r in measured),
                     "baseline_allocated_bytes":memory_baseline,
                     "peak_allocated_bytes":torch.cuda.max_memory_allocated(flow.device) if flow.device.type=="cuda" else None,
                     "peak_reserved_bytes":torch.cuda.max_memory_reserved(flow.device) if flow.device.type=="cuda" else None,
                     "timing_scope":"input tensor construction, strict stage/domain checks, all 128 SSPRK3 steps, mean loss, autograd.grad, finite-gradient checks, device synchronization; table preparation and JSON serialization separate"},
        "progress_artifact":str(progress),"source_sha256":sources}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--table",type=Path,default=HERE.parent/"reference/liquidity_field_table_v1.json")
    parser.add_argument("--cases",type=Path,default=HERE/"torch_crosscheck_cases_v1.json")
    parser.add_argument("--device",choices=["cpu","cuda"],required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--progress",type=Path,help="fresh JSONL checkpoint path; defaults to the working directory")
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("a new execution result is required")
    try:
        result=run(args)
    except Exception as exc:
        result={"schema":"hcsn-torch-crosscheck-result-v1","status":"error","requested_device":args.device,
                "error_type":type(exc).__name__,"message":str(exc),"optimizer_updates":0,
                "source_sha256":{"script":digest(__file__),"table":digest(args.table),"frozen_cases":digest(args.cases)}}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,allow_nan=False))
    if result["status"]!="pass":
        raise SystemExit(1)


if __name__=="__main__":
    main()
