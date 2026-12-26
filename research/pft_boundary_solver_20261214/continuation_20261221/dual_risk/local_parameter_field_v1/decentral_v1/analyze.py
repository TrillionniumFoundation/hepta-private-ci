"""Read-only two-owner transcript and centralized-reference verification."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def softplus(x):
    e=math.exp(-abs(x))
    return max(x,0.0)+math.log1p(e)


def probability(x):
    e=math.exp(-abs(x))
    return 1/(1+e) if x>=0 else e/(1+e)


def summarize(cells,coeff,lam,alpha):
    a={v["id"]:float.fromhex(v["a_hex"]) for v in coeff}
    if len(coeff)!=33 or set(a)!=set(range(33)):raise ValueError("coefficients incomplete or duplicated")
    losses=[];energies=[];residuals=[];weighted=[]
    for cell in cells:
        i=cell["id"];q=float.fromhex(cell["q_hex"]);s=float.fromhex(cell["s_hex"])
        if not math.isfinite(a[i]) or a[i]<0:raise ValueError("invalid diagnostic coefficient")
        residual=a[i]/q-lam*probability(s-a[i])
        losses.append(softplus(s-a[i]));energies.append(a[i]*a[i]/(2*q))
        residuals.append(abs(residual));weighted.append(q*residual*residual)
    f,e=math.fsum(losses),math.fsum(energies)
    lower=e+lam*(f-alpha)-.5*math.fsum(weighted)
    return {"loss":f,"energy":e,"stationarity_max":max(residuals),"dual_lower":lower,
            "primal_dual_gap":e-lower,"coefficients":[a[i] for i in range(33)]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study",type=Path,required=True)
    p.add_argument("--artifacts",type=Path,required=True)
    p.add_argument("--central",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    checks=[];report={"schema":"pft.local-field.two-owner-review.v1","completed":False,
        "model_calls":0,"third_panel_reads":0,"new_fits":0,"actual_candidate_changes":0}
    def check(name,passed,detail=None):
        checks.append({"name":name,"passed":bool(passed),"detail":detail})
        if not passed:raise ValueError("check failed: "+name)
    def equal(name,left,right):check(name,left==right)
    def near(name,left,right,tolerance):
        check(name,math.isfinite(left) and math.isfinite(right) and abs(left-right)<=tolerance,
              {"absolute_difference":abs(left-right),"tolerance":tolerance})
    try:
        source_manifest=read(args.study/"SOURCE_MANIFEST.json")
        for name,expected in source_manifest["files"].items():
            equal("source:"+name,digest((args.study/name).read_bytes()),expected)
        inputs=read(args.study/"INPUTS.json");protocol=read(args.study/"PROTOCOL.json")
        identities={"inputs_sha256":digest((args.study/"INPUTS.json").read_bytes()),
                    "protocol_sha256":digest((args.study/"PROTOCOL.json").read_bytes()),
                    "worker_sha256":digest((args.study/"shared_dual.py").read_bytes())}
        alpha=float.fromhex(inputs["alpha_hex"]);low,high=0.0,1.0
        rows_final=[];coefficients=[];workers=[];round_hashes={}
        for r in range(9):
            path=args.artifacts/("round_%02d.json"%r);raw=path.read_bytes();record=json.loads(raw)
            round_hashes[path.name]=digest(raw)
            equal("round"+str(r)+":completed",record["completed"],True)
            equal("round"+str(r)+":number",record["round"],r)
            equal("round"+str(r)+":errors",record["errors"],[None,None])
            equal("round"+str(r)+":reduction_failure",record["reduction_failure"],None)
            for key,value in identities.items():equal("round"+str(r)+":"+key,record[key],value)
            values=[high] if r==8 else [low+(high-low)*(j/64) for j in range(65)]
            if r<8:values[0],values[-1]=low,high
            lambdas=[v.hex() for v in values]
            owner_rows=[]
            for owner in (0,1):
                tag="round%d:owner%d"%(r,owner)
                request_raw=record["raw_requests"][owner].encode()
                response_raw=record["raw_outputs"][owner].encode()
                req=json.loads(request_raw);res=json.loads(response_raw)
                equal(tag+":raw_input_sha",res["input_sha256"],digest(request_raw))
                equal(tag+":input_cells",req["cells"],[c for c in inputs["cells"] if c["id"]%2==owner])
                equal(tag+":common_lambda",req["lambda_hex"],lambdas)
                for key,value in (("worker_source_sha256",identities["worker_sha256"]),
                    ("protocol_sha256",identities["protocol_sha256"]),("inputs_sha256",identities["inputs_sha256"])):
                    equal(tag+":"+key,req[key],value);equal(tag+":result:"+key,res[key],value)
                equal(tag+":request_mode",req["mode"],"owner")
                equal(tag+":result_mode",res["mode"],"owner")
                equal(tag+":owner",res["owner"],owner);equal(tag+":request_owner",req["owner"],owner)
                equal(tag+":round",res["round"],r);equal(tag+":request_round",req["round"],r)
                equal(tag+":completed",res["completed"],True)
                equal(tag+":cell_ids",res["cell_ids"],list(range(owner,33,2)))
                equal(tag+":lambda_echo",[v[0] for v in res["rows"]],lambdas)
                equal(tag+":column_names",res["columns"],
                    ["lambda_hex","loss_hex","energy_hex","max_gradient_abs_hex","max_bracket_width_hex"])
                equal(tag+":bisections",res["local_bisection_steps"],len(req["cells"])*len(values)*80)
                equal(tag+":payload_bytes",res["input_payload_bytes"],len(request_raw))
                equal(tag+":source_bytes",res["worker_source_bytes"],(args.study/"shared_dual.py").stat().st_size)
                for key in ("model_calls","third_panel_reads","actual_candidate_changes"):equal(tag+":"+key,res[key],0)
                for key in ("wall_seconds","cpu_seconds"):check(tag+":"+key,math.isfinite(res[key]) and res[key]>=0)
                for j,row in enumerate(res["rows"]):
                    decoded=[float.fromhex(v) for v in row]
                    check(tag+":finite_row"+str(j),len(row)==5 and all(math.isfinite(v) for v in decoded))
                    check(tag+":stationarity_row"+str(j),0<=decoded[3]<=1e-11)
                    check(tag+":nonnegative_row"+str(j),decoded[1]>=0 and decoded[2]>=0 and decoded[4]>=0)
                terminal=record["public_terminal_states"][owner]
                equal(tag+":terminal",terminal["state"],"succeeded");equal(tag+":exit",terminal["exit_code"],0)
                owner_rows.append(res["rows"]);workers.append(res)
                if r==8:
                    equal(tag+":coefficient_owner_ids",[v["id"] for v in res["coefficients"]],list(range(owner,33,2)))
                    coefficients.extend(res["coefficients"]);rows_final.append(res["rows"][0])
                    local_a={v["id"]:float.fromhex(v["a_hex"]) for v in res["coefficients"]}
                    local_loss=math.fsum(softplus(float.fromhex(c["s_hex"])-local_a[c["id"]]) for c in req["cells"])
                    local_energy=math.fsum(local_a[c["id"]]**2/(2*float.fromhex(c["q_hex"])) for c in req["cells"])
                    near(tag+":final_local_loss",float.fromhex(res["rows"][0][1]),local_loss,1e-12)
                    near(tag+":final_local_energy",float.fromhex(res["rows"][0][2]),local_energy,1e-12)
                else:equal(tag+":no_intermediate_candidate",res["coefficients"],[])
            losses=[math.fsum(float.fromhex(owner_rows[o][j][1]) for o in (0,1)) for j in range(len(values))]
            equal("round"+str(r)+":reduction",[v.hex() for v in losses],record["global_loss_hex"])
            equal("round"+str(r)+":bracket_before",[low.hex(),high.hex()],record["bracket_before_hex"])
            if r<8:
                check("round"+str(r)+":bracket",losses[0]>alpha and losses[-1]<=alpha)
                check("round"+str(r)+":monotonic",all(a+1e-12>=b for a,b in zip(losses,losses[1:])))
                selected=next(i for i,v in enumerate(losses) if v<=alpha)
                equal("round"+str(r)+":selection",record["selection"],selected)
                low,high=values[selected-1],values[selected]
            equal("round"+str(r)+":bracket_after",[low.hex(),high.hex()],record["bracket_after_hex"])
            equal("round"+str(r)+":request_byte_total",record["scalar_request_bytes"],
                  sum(len(v.encode()) for v in record["raw_requests"]))
            equal("round"+str(r)+":response_byte_total",record["scalar_response_bytes"],
                  sum(len(v.encode()) for v in record["raw_outputs"]))
            equal("round"+str(r)+":source_argument_bytes",record["repeated_source_argument_bytes"],
                  2*(args.study/"shared_dual.py").stat().st_size)
        check("final_bracket_width",0<high-low<=1e-13)
        measured=summarize(inputs["cells"],coefficients,high,alpha)
        central=read(args.central)
        central_input_raw=(args.central.parent/"INPUT.json").read_bytes()
        central_input=json.loads(central_input_raw)
        equal("central.input_sha",central["input_sha256"],digest(central_input_raw))
        equal("central.input_cells",central_input["cells"],inputs["cells"])
        equal("central.input_alpha",central_input["alpha_hex"],inputs["alpha_hex"])
        equal("central.input_mode",central_input["mode"],"central")
        equal("central.round_count",len(central["rounds"]),8)
        for name,expected in inputs["source_sha256"].items():
            equal("original_candidate_unchanged:"+name,
                digest((args.study.parent/"cloud_fit_v1/run_v1"/name).read_bytes()),expected)
        equal("central.completed",central["completed"],True);equal("central.mode",central["mode"],"central")
        for key,value in (("worker_source_sha256",identities["worker_sha256"]),
            ("protocol_sha256",identities["protocol_sha256"]),("inputs_sha256",identities["inputs_sha256"])):
            equal("central."+key,central[key],value)
        equal("central.lambda_evaluations",central["global_lambda_evaluations"],521)
        equal("central.bisections",central["local_bisection_steps"],1375440)
        c_lambda=float.fromhex(central["final_bracket_hex"][1])
        reference=summarize(inputs["cells"],central["coefficients"],c_lambda,alpha)
        check("distributed.original_budget",measured["loss"]<=alpha)
        check("central.original_budget",reference["loss"]<=alpha)
        for label,v in (("distributed",measured),("central",reference)):
            check(label+".stationarity",v["stationarity_max"]<=1e-11)
            check(label+".floating_gap",abs(v["primal_dual_gap"])<=1e-10)
        coefficient_error=max(abs(a-b) for a,b in zip(measured["coefficients"],reference["coefficients"]))
        check("central_coefficient_comparison",coefficient_error<=1e-9)
        near("central_loss_comparison",measured["loss"],reference["loss"],1e-11)
        near("central_energy_comparison",measured["energy"],reference["energy"],1e-10)
        accounting=read(args.artifacts/"CONTROLLER_ACCOUNTING.json")
        equal("accounting.round_count",len(accounting["rounds"]),9)
        tool_calls=[call for row in accounting["rounds"] for call in row["calls"]]
        for r,row in enumerate(accounting["rounds"]):
            equal("accounting.round"+str(r),row["round"],r)
            phases=[v["phase"] for v in row["calls"]]
            equal("accounting.starts"+str(r),phases.count("start"),2)
            equal("accounting.receipts"+str(r),sum(p in ("private_receipt","public_receipt") for p in phases),2)
        report.update(completed=True,distributed=measured,central=reference,
            coefficient_max_abs_difference=coefficient_error,final_lambda=high,bracket_width=high-low,
            distributed_worker_cpu_seconds=sum(w["cpu_seconds"] for w in workers),
            distributed_worker_wall_sum_seconds=sum(w["wall_seconds"] for w in workers),
            central_worker_cpu_seconds=central["cpu_seconds"],central_worker_wall_seconds=central["wall_seconds"],
            H_call_wall_sum_ms=sum(c["wall_ms"] for c in tool_calls),
            H_request_serialized_bytes=sum(c["request_payload_bytes"] for c in tool_calls),
            H_response_serialized_bytes=sum(c["response_payload_bytes"] or 0 for c in tool_calls),
            per_round_wall_including_receipts_ms=[r["wall_including_receipt_ms"] for r in accounting["rounds"]],
            physical_owner_processes=len(workers),local_bisection_steps=sum(w["local_bisection_steps"] for w in workers),
            round_file_sha256=round_hashes,central_results_sha256=digest(args.central.read_bytes()),
            inputs_sha256=identities["inputs_sha256"],protocol_sha256=identities["protocol_sha256"],
            limitations=["Ordinary binary64 diagnostics, not interval bounds.",
                "Fixed 33 cached scalar cells, not decentralized foundation-model training.",
                "No speedup, privacy or secure aggregation claim.",
                "Tool serialization bytes are not encrypted transport bytes.",
                "Final audit publication cost is outside the measured controller window."])
    except Exception as error:
        report["failure"]={"type":type(error).__name__,"message":str(error)}
    report["checks"]=checks;report["all_checks_passed"]=report["completed"] and all(v["passed"] for v in checks)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x") as stream:json.dump(report,stream,indent=2,allow_nan=False);stream.write("\n")
    print(json.dumps({"completed":report["completed"],"all_checks_passed":report["all_checks_passed"],
        "checks":len(checks),"output_sha256":digest(args.output.read_bytes())}))
    return 0 if report["all_checks_passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
