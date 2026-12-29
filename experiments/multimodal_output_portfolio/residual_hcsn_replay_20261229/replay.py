"""Replay all frozen continuous actors through actual HCSN and unknown U/Z."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import traceback

import numpy as np

from ..finite_ndu_hcsn_bridge_20261229.finite_control import Profile, roots
from ..finite_ndu_hcsn_bridge_20261229.torch_bridge import load_flow, PINS
from ..residual_controller_20261229.policy_residual import PolicyBatch, feasible
from ..residual_controller_20261229.train import contexts, features, forward


def actual_outputs(model, q, budgets):
    import torch
    def flow(service):
        coefficients = model.affine_coefficients(torch.full_like(service,.825),torch.zeros_like(service),.05*service,.8*service)
        b0 = torch.full_like(service[:,0],.25); a0 = torch.full_like(b0,4/9)
        return model.renewal_scan(coefficients,(b0,a0),"sequential")
    n = len(q); x, late = q[:,0], q[:,1:]
    staged = torch.stack((x[:,None,:].expand(-1,4,-1),late),dim=2)*budgets[:,None,None,None]
    boundary, ready = flow(staged.reshape(-1,2,4)); boundary = boundary.reshape(n,4,2,4)
    calibration, _ = flow(budgets[:,None,None]); scale = calibration[:,0,0]-.25
    early = (boundary[:,0,0,:]-.25)/scale[:,None]
    final = (boundary[:,:,1,:]-.25)/scale[:,None,None]
    diagnostics = {"ready_error":float((ready-4/9).abs().max().detach()),
                   "replicated_early_error":float((boundary[:,:,0,:]-boundary[:,:1,0,:]).abs().max().detach())}
    return early, final, diagnostics


def solve_actual(q, early, final, batch):
    """Only actual flow terminal values enter these implicit NDU roots."""
    p, cost = batch.p, batch.cost
    stopped = 2*early-1-(early*early).sum(axis=1)[:,None]
    terminal = -((final-np.eye(4))**2).sum(axis=2)
    late, r1, _ = roots(terminal-cost[:,None]*q[:,1:].sum(axis=2),0,0,p)
    successor = np.concatenate((stopped,late),axis=1)
    mean = (successor*batch.probability).sum(axis=1)
    z = np.einsum("ne,ne,nek->nk",successor,batch.probability,batch.inverse_xi)
    value, r0, _ = roots(mean,-cost*q[:,0].sum(axis=1)/p.dt,np.linalg.norm(z,axis=1),p)
    h0 = 1+p.dt*p.discount+p.dt*p.utility_curvature*np.tanh(value)
    h1 = 1+p.dt*p.discount+p.dt*p.utility_curvature*np.tanh(late)
    fz = -p.risk_weight*z/np.hypot(1,np.linalg.norm(z,axis=1))[:,None]
    w = batch.probability*(1+p.dt*np.einsum("nk,nek->ne",fz,batch.inverse_xi))/h0[:,None]
    return {"value":value,"z":z,"late_value":late,"root_residual":r0,"late_residual":r1,"weights":w,"h0":h0,"h1":h1}


def autograd_checks(model, profile, q):
    import torch
    batch = PolicyBatch([profile]); budgets = torch.tensor([profile.budget],dtype=torch.float64)
    qt = torch.tensor(q[None],dtype=torch.float64,requires_grad=True)
    early, final, _ = actual_outputs(model,qt,budgets)
    actual = solve_actual(q[None],early.detach().numpy(),final.detach().numpy(),batch)
    stop = 2*early-1-early.square().sum(dim=1)[:,None]
    terminal = -(final-torch.eye(4,dtype=torch.float64)).square().sum(dim=2)
    w = torch.tensor(actual["weights"],dtype=torch.float64)
    factor = torch.tensor(actual["weights"][:,4:]/actual["h1"],dtype=torch.float64)
    cost = batch.cost[0]
    surrogate = (w[:,:4]*stop).sum()+(factor*(terminal-cost*qt[:,1:].sum(dim=2))).sum()-cost/actual["h0"][0]*qt[:,0].sum()
    derivative = torch.autograd.grad(surrogate,qt)[0].detach().numpy()[0]
    reference = batch.evaluate(q[None]); full_error = float(abs(derivative-reference["gradient"][0]).max())
    endpoints = np.zeros((4,5,4)); endpoints[1,0,0] = 1
    endpoints[2,1:] = np.eye(4); endpoints[3,0] = .1
    for j in range(4):
        endpoints[3,j+1,(j+1)%4] = .6
    directions = endpoints-q; finite_differences = []
    for direction in directions:
        values = []
        for amount in (2e-5,4e-5):
            point = q+amount*direction; assert feasible(point)
            e,f,_ = actual_outputs(model,torch.tensor(point[None],dtype=torch.float64),budgets)
            values.append(solve_actual(point[None],e.numpy(),f.numpy(),batch)["value"][0])
        finite_differences.append((-3*actual["value"][0]+4*values[0]-values[1])/(4e-5))
    products = np.sum(derivative[None]*directions,axis=(1,2))
    fd_error = float(abs(products-finite_differences).max())
    assert full_error < 1e-9 and fd_error < 2e-7
    return {"full_gradient_error":full_error,"directional_finite_difference_error":fd_error,
            "directions":4}, {"actual_gradient":derivative,"analytic_gradient":reference["gradient"][0],
            "directions":directions,"directional_autograd":products,"directional_fd":np.array(finite_differences)}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--upstream-dir",type=Path,required=True)
    parser.add_argument("--training-dir",type=Path,required=True); parser.add_argument("--assessment-dir",type=Path,required=True)
    parser.add_argument("--output-dir",type=Path,required=True); args = parser.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=False); source = Path(__file__).parent
    protocol = json.loads((source/"PRE_RUN_PROTOCOL.json").read_text())
    report = {"schema":"hepta.frozen-actor-actual-hcsn-replay.v1","all_passed":False,"training_steps":0,
              "actor_parameters_updated":0,"policies":[],"autograd":[],"source_sha256":{},"input_sha256":{}}
    arrays = {}; started = time.perf_counter()
    try:
        import torch
        torch.set_num_threads(1); report["torch"] = torch.__version__
        for name in ("__init__.py","replay.py","THEORY_ZH.md","PRE_RUN_PROTOCOL.json"):
            report["source_sha256"][name] = hashlib.sha256((source/name).read_bytes()).hexdigest()
        actor_source = source.parent/"residual_controller_20261229"
        freeze_path = actor_source/"SOURCE_FREEZE.json"
        assert hashlib.sha256(freeze_path.read_bytes()).hexdigest() == protocol["actor_source_freeze_sha256"]
        actor_freeze = json.loads(freeze_path.read_text())
        for name,record in actor_freeze["files"].items():
            assert hashlib.sha256((actor_source/name).read_bytes()).hexdigest() == record["sha256"]
        bridge_source = source.parent/"finite_ndu_hcsn_bridge_20261229"
        for name,digest in actor_freeze["base_files"].items():
            assert hashlib.sha256((bridge_source/name).read_bytes()).hexdigest() == digest
        assert hashlib.sha256((bridge_source/"torch_bridge.py").read_bytes()).hexdigest() == "b451ba46889b1a22f6aaad33437047d0160bde80539509c488edd4b28ba60c68"
        actor_protocol_path = actor_source/"PRE_RUN_PROTOCOL.json"
        assert hashlib.sha256(actor_protocol_path.read_bytes()).hexdigest() == protocol["actor_protocol_sha256"]
        actor_protocol = json.loads(actor_protocol_path.read_text()); profiles = contexts(actor_protocol["heldout_cartesian"])
        known = actor_protocol["known_regression"]; profiles.append(Profile(**{k:v for k,v in known.items() if k != "previously_observed"}))
        seal_path = args.assessment_dir/"ACTOR_BEFORE_ORACLE.json"; seal = json.loads(seal_path.read_text())
        actor_path = args.assessment_dir/"ACTOR_EVALUATION.npz"; training_path = args.training_dir/"TRAINING.json"
        training = json.loads(training_path.read_text()); assert training["all_passed"]
        assert training["source_freeze_sha256"] == protocol["actor_source_freeze_sha256"]
        assert training["protocol_sha256"] == protocol["actor_protocol_sha256"]
        assert hashlib.sha256(actor_path.read_bytes()).hexdigest() == seal["actor_evaluation_sha256"]
        for path in (seal_path,actor_path,training_path):
            report["input_sha256"][path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        artifact = np.load(actor_path,allow_pickle=False); seeds = actor_protocol["seeds"]
        expected_contexts = np.array([[p.budget,p.deadline_probability,p.service_cost] for p in profiles])
        assert np.array_equal(artifact["contexts"],expected_contexts)
        for i,seed in enumerate(seeds):
            assert training["seeds"][i]["seed"] == seed
            path = args.training_dir/f"final_{seed}.npz"; digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest == seal["weight_sha256"][str(seed)] == training["seeds"][i]["weight_sha256"]
            report["input_sha256"][path.name] = digest
            weights = {k:v for k,v in np.load(path,allow_pickle=False).items()}
            reconstruction = float(abs(forward(weights,features(profiles))[0]-artifact["raw_q"][i]).max())
            assert reconstruction < 5e-13
        assert PINS == protocol["upstream_sha256"]; model = load_flow(args.upstream_dir)
        report["upstream_sha256"] = PINS; report["upstream_commit"] = protocol["upstream_commit"]
        report["raw_actor_gate_outcomes"] = [row["raw_primary_gate_passed"] for row in seal["seed_results"]]
        report["refinement_target_failures"] = [row["refinement_target_failures"] for row in seal["seed_results"]]
        batch = PolicyBatch(profiles*len(seeds)); budgets = torch.tensor([p.budget for p in batch.profiles],dtype=torch.float64)
        count = 0
        for label in ("raw","refined"):
            saved = artifact[label+"_q"]; assert saved.shape == (len(seeds),len(profiles),5,4)
            q = saved.reshape(-1,5,4); assert feasible(q)
            early, final, flow = actual_outputs(model,torch.tensor(q,dtype=torch.float64),budgets)
            e,f = early.numpy(),final.numpy(); actual = solve_actual(q,e,f,batch); reference = batch.evaluate(q)
            expected_early = -np.expm1(-batch.alpha[:,None]*q[:,0])/batch.denominator[:,None]
            expected_final = -np.expm1(-batch.alpha[:,None,None]*(q[:,:1]+q[:,1:]))/batch.denominator[:,None,None]
            output_error = max(float(abs(e-expected_early).max()),float(abs(f-expected_final).max()))
            value_error = float(abs(actual["value"]-reference["value"]).max()); z_error = float(abs(actual["z"]-reference["z"]).max())
            assert output_error < 2e-12 and max(value_error,z_error) < 5e-11
            assert max(flow.values()) < 2e-13
            report["policies"].append({"method":label,"count":len(q),"max_output_error":output_error,
                "max_value_error":value_error,"max_z_error":z_error,"root_residual":actual["root_residual"],
                "late_residual":actual["late_residual"],"flow":flow})
            for name,data in (("actual_early",e),("actual_final",f),("actual_value",actual["value"]),
                              ("actual_z",actual["z"]),("reference_value",reference["value"]),("reference_z",reference["z"])):
                arrays[label+"_"+name] = data
            row,gradient_arrays = autograd_checks(model,profiles[-1],saved[0,-1])
            row.update({"seed":seeds[0],"context_index":len(profiles)-1,"method":label}); report["autograd"].append(row)
            arrays.update({label+"_"+name:data for name,data in gradient_arrays.items()}); count += len(q)
        assert count == protocol["expected_policies"]
        report["all_passed"] = True; report["replayed_policies"] = count
        np.savez_compressed(args.output_dir/"ACTUAL_FLOW_POLICY_REPLAY.npz",**arrays)
    except Exception:
        report["failure"] = traceback.format_exc()
        raise
    finally:
        report["elapsed_seconds"] = time.perf_counter()-started
        (args.output_dir/"REPLAY_QUALIFICATION.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(json.dumps(report),flush=True)


if __name__ == "__main__":
    main()
