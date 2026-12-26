"""Independent NumPy objective replay; never fits or starts a scientific owner."""
import json
from pathlib import Path
import numpy as np
import coordinator as c
from math_core import decode, digest, encode, matrix_values
from records import canonical, frames, load

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"run_v1"
model=c.model_at(OUT)
with np.load(OUT/"DATA.npz",allow_pickle=False) as z: data={k:z[k] for k in z.files}
def logp(x):
    x=x-x.max(axis=1,keepdims=True)
    return x-np.log(np.exp(x).sum(axis=1,keepdims=True))
def objective(b,d,mu):
    p=logp(d["base"]+d["phi"]@b.T)
    dp=np.exp(p); dp[np.arange(len(p)),d["labels"]]-=1
    loss=-np.sum(d["weights"]*p[np.arange(len(p)),d["labels"]])
    grad=(d["weights"][:,None]*dp).T@d["phi"]
    ap=logp(d["anchor_base"]+d["anchor_phi"]@b.T)
    q=d["anchor_probs"]; lq=np.zeros_like(q); np.log(q,out=lq,where=q>0)
    loss+=np.sum(d["anchor_weights"][:,None]*q*(lq-ap))
    grad+=(d["anchor_weights"][:,None]*(np.exp(ap)-q)).T@d["anchor_phi"]
    return float(loss+mu*np.sum(b*b)/2),grad+mu*b
states=[load(OUT/"states"/(str(i).zfill(3)+".json")) for i in range(25)]
trajectory=np.array([matrix_values(s["parameters"]) for s in states])
assert trajectory.shape==(25,8,12) and np.array_equal(trajectory[0],np.zeros((8,12)))
errors={"local_gradient":0.,"local_loss":0.,"global_update":0.}
owners={}
for owner in (0,1):
    folder=OUT/("owner_"+str(owner))
    messages=frames(OUT,owner)
    paths=sorted((folder/"frames").glob("*.line"))
    binding=load(folder/"BINDING.json")
    assert len(messages)==26 and [m["sequence"] for m in messages]==list(range(26))
    for m in messages:
        assert m["owner"]==owner and m["model_id"]==model["model_id"] and m["session"]==model["session"]
    ready,terminal=messages[0],messages[-1]
    assert ready["kind"]=="ready" and ready["pid"]==binding["pid"] and ready["boot_sha256"]==binding["boot_sha256"]
    assert ready["source"]=={n:model["sources"][n] for n in ("math_core.py","tty_owner.py")}
    assert ready["shard_sha256"]==model["shards"][str(owner)]
    assert terminal["kind"]=="terminal" and terminal["completed"] and terminal["completed_rounds"]==24 and terminal["compute_calls"]==24
    status=load(folder/"STATUS.json")
    assert status["status"]["state"]=="exited" and status["status"]["exit_code"]==0 and status["output_complete"]
    assert status["status"]["pid"]==binding["pid"] and status["status"]["boot_sha256"]==binding["boot_sha256"]
    shard={k:v[owner::2] for k,v in data.items()}
    derived_request_bytes=0
    for i,m in enumerate(messages[1:-1]):
        assert m["kind"]=="gradient" and m["round"]==i and m["compute_calls"]==i+1
        assert m["parameter_sha256"]==states[i]["parameters"]["sha256"]
        assert states[i+1]["contribution_sha256"][owner]==digest(paths[i+1].read_bytes())
        loss,g=objective(trajectory[i],shard,0.)
        errors["local_gradient"]=max(errors["local_gradient"],float(np.max(np.abs(g-np.array(matrix_values(m["gradient"]))))))
        errors["local_loss"]=max(errors["local_loss"],abs(loss-m["local_loss"]))
        derived_request_bytes+=len(encode({"owner":owner,"model_id":model["model_id"],"session":model["session"],
            "command":"evaluate","round":i,"parameters":states[i]["parameters"]}).encode("ascii"))
    derived_request_bytes+=len(encode({"owner":owner,"model_id":model["model_id"],"session":model["session"],"command":"stop"}).encode("ascii"))
    assert terminal["input_bytes"]==derived_request_bytes
    response_bytes=sum(p.stat().st_size for p in paths)
    assert terminal["output_bytes_before_terminal"]+paths[-1].stat().st_size==response_bytes
    assert load(folder/"CURSOR.json")["offset"]==response_bytes
    closes=[load(p) for p in (folder/"tools").glob("*.json") if load(p)["phase"]=="close"]
    assert closes
    owners[str(owner)]={"binding":binding,"hostname_sha256":ready["hostname_sha256"],"compute_calls":24,
      "observed_input_bytes":terminal["input_bytes"],"derived_expected_request_bytes":derived_request_bytes,
      "archived_response_bytes":response_bytes,"kernel_cpu_sum":sum(m["kernel_cpu"] for m in messages[1:-1]),
      "kernel_wall_sum":sum(m["kernel_wall"] for m in messages[1:-1]),
      "process_cpu_before_terminal":terminal["owner_cpu_before_terminal"],"main_wall_before_terminal":terminal["owner_wall_before_terminal"],
      "observed_exit_code":0,"output_complete":True,"close_attempts":closes}
for i in range(24):
    assert states[i+1]["round"]==i+1
    assert states[i+1]["previous_state_sha256"]==digest((OUT/"states"/(str(i).zfill(3)+".json")).read_bytes())
    _,g=objective(trajectory[i],data,model["mu"])
    errors["global_update"]=max(errors["global_update"],float(np.max(np.abs(trajectory[i]-model["step"]*g-trajectory[i+1]))))
central=frames(OUT,"central")[0]
assert central["kind"]=="reference" and central["completed"] and central["steps"]==model["steps"]
assert central["owner"]=="central" and central["model_id"]==model["model_id"] and central["session"]==model["session"]
assert central["source"]=={n:model["sources"][n] for n in ("math_core.py","reference.py")}
assert central["shard_sha256"]==model["full_json_sha256"]
assert digest((OUT/"FULL.json").read_bytes())==model["full_json_sha256"]
assert central["pid"]==load(OUT/"owner_central"/"BINDING.json")["pid"]
scalar=np.array([matrix_values(p) for p in central["trajectory"]])
assert digest((OUT/"SINGLE_TRAJECTORIES.npz").read_bytes())==model["single_trajectories_sha256"]
with np.load(OUT/"SINGLE_TRAJECTORIES.npz",allow_pickle=False) as z: original=z["central_0"]
cs=load(OUT/"owner_central"/"STATUS.json")
assert cs["status"]["state"]=="exited" and cs["status"]["exit_code"]==0 and cs["output_complete"]
assert any(load(p)["phase"]=="close" for p in (OUT/"owner_central"/"tools").glob("*.json"))
assert central["hostname_sha256"]==owners["0"]["hostname_sha256"]
assert central["boot_sha256"]==owners["0"]["binding"]["boot_sha256"]
assert owners["0"]["hostname_sha256"]!=owners["1"]["hostname_sha256"]
assert owners["0"]["binding"]["boot_sha256"]!=owners["1"]["binding"]["boot_sha256"]
errors["all_states_vs_numpy_central"]=float(np.max(np.abs(trajectory-original)))
errors["all_states_vs_same_kernel_central"]=float(np.max(np.abs(trajectory-scalar)))
loss,g=objective(trajectory[-1],data,model["mu"])
probability_error=max(float(np.max(np.abs(np.exp(logp(data[p+"base"]+data[p+"phi"]@trajectory[-1].T))-
    np.exp(logp(data[p+"base"]+data[p+"phi"]@original[-1].T))))) for p in ("","anchor_"))
gates={"all_numeric_comparisons":max(errors.values())<=1e-11,"output_consistency":probability_error<=1e-11,
       "final_gradient_small":float(np.linalg.norm(g))<=1e-6}
result={"schema":"pft.two-host.recovered-independent-result.v1","model_id":model["model_id"],
 "functional_all_gates_passed":all(gates.values()),"gates":gates,"cost_accounting_complete":False,"overall_registered_trial_complete":False,
 "scientific_owner_starts":2,"owner_restarts":0,"gradient_calls_per_owner":24,"recovered_original_gradient_rounds":19,"new_gradient_rounds_after_migration":5,
 "states_checked":25,"local_gradient_coordinates_checked":48*8*12,"errors":errors,"maximum_output_probability_error":probability_error,
 "final_objective":loss,"final_gradient_norm":float(np.linalg.norm(g)),"owners":owners,
 "same_kernel_central":{"kernel_wall":central["kernel_loop_wall"],"kernel_cpu":central["kernel_loop_cpu"],"pid":central["pid"]},
 "original_prepare_to_result_monotonic_duration":None,
 "missing_evidence":"Pre-migration local H/round receipts and coordinator clocks were lost. Surviving raw owner frames and host CPU/main-wall are observations; expected request bytes are derived. No complete-trial performance/speedup claim.",
 "scope":"Two configured hosts over authenticated H transport and a centralized coordinator; fingerprint distinction is not independent ownership, fault-domain or consensus evidence.",
 "verifier_source_sha256":digest(Path(__file__).read_bytes()),"frozen_sources":model["sources"],
 "source_commits":{"initial":"fe946ce5497024a9f0c27cbaf972428df82007ef","amendment":"142e859526751d50bcbbf2184eac8707c41701f7","recovery":"b71ffcd82520380f9735eeb72e1d7ac96edf2ea7"}}
with (OUT/"RESULTS_RECOVERED.json").open("xb") as f: f.write(canonical(result))
np.savez(OUT/"RECOVERED_TRAJECTORIES.npz",distributed=trajectory,numpy_central=original,scalar_central=scalar)
manifest={str(p.relative_to(OUT)):{"bytes":p.stat().st_size,"sha256":digest(p.read_bytes())} for p in sorted(OUT.rglob("*")) if p.is_file() and p.name!="MANIFEST_RECOVERED.json"}
with (OUT/"MANIFEST_RECOVERED.json").open("xb") as f: f.write(canonical(manifest))
print(json.dumps({"functional_all_gates_passed":all(gates.values()),"cost_accounting_complete":False,
 "errors":errors,"final_gradient_norm":result["final_gradient_norm"],"maximum_output_probability_error":probability_error},sort_keys=True))
