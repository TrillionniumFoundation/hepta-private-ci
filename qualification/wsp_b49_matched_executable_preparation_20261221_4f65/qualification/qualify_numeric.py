"""Frozen synthetic-only gradient, projection, cone and storage checks."""
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
DENIED=[ROOT/name for name in ("inputs","common_inputs","retained_protected2271","library_inputs","execution_v1")]
denials=[]
def audit(event,args):
    if event=="open" and args and isinstance(args[0],(str,bytes,os.PathLike)):
        path=Path(os.fsdecode(args[0])).resolve()
        if any(path.is_relative_to(p) for p in DENIED):
            denials.append(str(path));raise PermissionError("synthetic qualification denies real scientific inputs")
sys.addaudithook(audit)
sys.dont_write_bytecode=True
sys.path[:0]=[str(ROOT/"source"),str(ROOT/"dependencies/torch_site"),str(ROOT/"dependencies/clarabel_site")]
import matched_io as io
import matched_core as core
import common_problem


def checkpoint(q_first=0.,b_values=None):
    header={"network.w1":{"dtype":"F32","shape":[48,85],"data_offsets":[0,16320]},
            "network.b1":{"dtype":"F32","shape":[48],"data_offsets":[16320,16512]},
            "network.w2":{"dtype":"F32","shape":[4,48],"data_offsets":[16512,17280]},
            "network.b2":{"dtype":"F32","shape":[4],"data_offsets":[17280,17296]}}
    encoded=json.dumps(header,separators=(",",":")).encode();io.need(len(encoded)<=288,"synthetic header")
    raw=bytearray(struct.pack("<Q",288)+encoded+b" "*(288-len(encoded))+b"\0"*17296)
    raw[16808:16812]=struct.pack("<f",q_first)
    if b_values is not None:
        raw[17384:17576]=struct.pack("<48f",*b_values[:48]);raw[17588:17592]=struct.pack("<f",b_values[48])
    return bytes(raw)


def main():
    protocol_raw=(ROOT/"qualification/NUMERIC_PROTOCOL_FROZEN.json").read_bytes();protocol=json.loads(protocol_raw)
    for name,item in protocol["source_pins"].items():io.checked({"path":str(ROOT/"source"/name),**item})
    io.need(io.pin(Path(__file__).read_bytes())==protocol["test_source"],"frozen synthetic script")
    out=ROOT/"qualification/numeric_execution_v1";out.mkdir();io.sync_dir(out.parent)
    io.save(out/"CLAIM.json",{"key":protocol["key"],"protocol_sha256":io.pin(protocol_raw)["sha256"],"real_input_reads_allowed":False})
    started=time.monotonic();cpu=time.process_time();counts={};findings=[];success=False
    def ledger(kind,fields):counts[kind]=counts.get(kind,0)+1
    def check(value,message):io.need(value,message);findings.append(message)
    try:
        import numpy as np
        import torch
        import scipy.sparse as sparse
        import clarabel
        import threadpoolctl
        torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.set_default_dtype(torch.float64)
        torch.use_deterministic_algorithms(True);threadpoolctl.threadpool_limits(limits=1)
        check(torch.__version__=="2.9.1+cpu" and clarabel.__version__=="0.11.1","locked numerical versions")
        def frozen(values):
            a=np.asarray(values,dtype="<f8");a.flags.writeable=False;return a
        problem=core.Problem(H=frozen([[1,0],[0,1],[1,1]]),lower=frozen([1,1,2]),upper=frozen([1,1,2]),
            start=frozen([0,0]),center=frozen([0,0]),box_lo=frozen([-2,-2]),box_hi=frozen([2,2]),radius=.5)
        H,lo,hi=(torch.tensor(x.copy(),dtype=torch.float64) for x in (problem.H,problem.lower,problem.upper))
        b=torch.tensor([.25,-.125],dtype=torch.float64,requires_grad=True)
        loss=core.torch_interval_loss(H,lo,hi,b,torch);counts["independent_derivative_forward_calls"]=1
        loss.backward();counts["independent_derivative_backward_calls"]=1
        check(float(loss)==float(F(57,64)),"exact dyadic shared loss")
        check(b.grad.tolist()==[-.875,-1.0],"autograd equals independent analytic gradient")
        finite=[];step=2.**-20
        for coordinate in range(2):
            minus=b.detach().clone();plus=b.detach().clone();minus[coordinate]-=step;plus[coordinate]+=step
            a=core.torch_interval_loss(H,lo,hi,minus,torch);c=core.torch_interval_loss(H,lo,hi,plus,torch)
            counts["independent_derivative_forward_calls"]+=2;finite.append(float((c-a)/(2*step)))
        check(max(abs(x-y) for x,y in zip(finite,[-.875,-1.]))<1e-10,"central-difference derivative independently agrees")
        P,q,A,rhs,cones=core.compile_conic(problem,np,sparse,clarabel)
        bv=np.array([.25,-.125]);z=problem.H@bv
        lifted=np.r_[bv,np.maximum(problem.lower-z,0),np.maximum(z-problem.upper,0)]
        slack=rhs-A@lifted
        check(A.shape==(19,8) and P.shape==(8,8),"literal epigraph and SOC dimensions")
        check((slack[:16]>=0).all() and slack[16]>=np.linalg.norm(slack[17:]),"epigraph signs and centered SOC slack")
        check(float(lifted@(P@lifted)/2)==3*float(loss),"raw cone objective is N times identical mean loss")
        state={"expected_settings_repr":protocol["settings_repr"]}
        point,solution=core.direct_once(problem,np,sparse,clarabel,ledger,protocol["settings"],state)
        check(str(solution.status)=="Solved","single synthetic cone solve completed")
        check(np.max(np.abs(point-np.array([math.sqrt(.125)]*2)))<5e-6,"active-radius endpoint matches analytic optimum")
        io.save(out/"SYNTHETIC_CONE_TERMINAL.json",{"status":str(solution.status),"iterations":int(solution.iterations),
                  "point":point.tolist(),"obj_val":float(solution.obj_val),"real_model":False})
        projected=core.project_common_domain(np.array([2.,2.]),problem,np,ledger)
        check(np.max(np.abs(projected-np.array([math.sqrt(.125)]*2)))<1e-15,"64-step projection matches active-radius analytic solution")
        unchanged=np.array([.1,-.2]);inside=core.project_common_domain(unchanged,problem,np,ledger)
        check(inside.tobytes()==unchanged.tobytes(),"projection preserves feasible vector words")
        boxed=core.Problem(problem.H,problem.lower,problem.upper,problem.start,problem.center,frozen([-.25,-.25]),frozen([.25,.25]),1.)
        box_result=core.project_common_domain(np.array([2.,0.]),boxed,np,ledger)
        check(box_result.tolist()==[.25,0.],"projection respects active box")
        empty=core.Problem(problem.H,problem.lower,problem.upper,problem.start,problem.center,frozen([.2,.2]),frozen([.3,.3]),.25)
        try:core.project_common_domain(np.array([1.,1.]),empty,np,ledger)
        except ValueError:findings.append("empty box-ball intersection rejected")
        else:raise ValueError("empty box-ball intersection was accepted")
        bp_state={}
        endpoint,trace=core.bp_once(problem,np,torch,ledger,bp_state,steps=2)
        check(counts["neural_backward_completed"]==2 and counts["adam_update_completed"]==2
              and counts["surrogate_forward_completed"]==3,"two real autograd functional updates and final forward")
        check((endpoint>0).all() and np.linalg.norm(endpoint)<=.5,"synthetic BP moves down analytic loss inside common domain")
        synthetic_parent=checkpoint();synthetic_reference=checkpoint(q_first=5.)
        storage_counts={}
        def progress(kind,index):storage_counts[kind]=storage_counts.get(kind,0)+1
        first,g1,_=common_problem.store_once(synthetic_parent,synthetic_reference,[0.]*49,progress)
        check(first==synthetic_parent and g1["full196_to_independent_R_squared"]=="25"
              and g1["parent_B49_delta_squared"]=="0" and not g1["geometry_pass"],
              "full196 independent R rejects unchanged-parent candidate when fixed Q contributes 25")
        second_reference=checkpoint(b_values=[.5]*49)
        second,g2,_=common_problem.store_once(synthetic_parent,second_reference,[.5]*49,progress)
        check(second==second_reference and g2["full196_to_independent_R_squared"]=="0"
              and g2["parent_B49_delta_squared"]=="49/4" and g2["geometry_pass"],
              "independent R zero does not mean zero parent edit")
        check(storage_counts["storage_coordinate_completed"]==98,"both synthetic49 storage passes completed")
        io.save(out/"SYNTHETIC_R4_COUNTEREXAMPLES.json",{"first":g1,"second":g2,"counts":storage_counts})
        check(not denials,"no attempted real scientific input reads")
        success=True
    except BaseException as error:
        io.write(out/"EXCEPTION.txt",traceback.format_exc().encode())
        findings.append("FAILED: "+repr(error))
    finally:
        result={"key":protocol["key"],"status":"PASS" if success else "FAIL","checks":findings,"counts":counts,
            "real_model_calls":0,"real_training_steps":0,"real_scientific_solver_calls":0,"real_weight_candidates":0,
            "synthetic_solver_calls":counts.get("conic_solve_started",0),
            "synthetic_autograd_backward_calls":counts.get("neural_backward_started",0)+counts.get("independent_derivative_backward_calls",0),
            "synthetic_Torch_surrogate_forwards":counts.get("surrogate_forward_started",0)+counts.get("independent_derivative_forward_calls",0),
            "synthetic_Adam_updates":counts.get("adam_update_started",0),
            "synthetic_stored_checkpoint_byte_objects":2 if success else None,
            "real_input_access_denials":denials,"CPU_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-started}
        io.save(out/"RESULT.json",result);print(json.dumps(result,sort_keys=True),flush=True)
    raise SystemExit(0 if success else 1)


if __name__=="__main__":main()
