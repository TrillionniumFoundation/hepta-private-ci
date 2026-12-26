"""Frozen two-owner scalar dual experiment. Pure stdlib; no model or arrays."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import sys
import time

LOCAL_STEPS=80
INTERVALS=64
ROUNDS=8
COLUMNS=["lambda_hex","loss_hex","energy_hex","max_gradient_abs_hex","max_bracket_width_hex"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def softplus(x):
    return x+math.log1p(math.exp(-x)) if x>=0 else math.log1p(math.exp(x))


def sigmoid(x):
    if x>=0:
        return 1.0/(1.0+math.exp(-x))
    e=math.exp(x)
    return e/(1.0+e)


def local_root(q,s,lam):
    lo,hi=0.0,lam*q
    if not math.isfinite(hi):
        raise ValueError("nonfinite root bracket")
    for unused in range(LOCAL_STEPS):
        mid=lo+(hi-lo)*0.5
        gradient=mid/q-lam*sigmoid(s-mid)
        if gradient>0: hi=mid
        else: lo=mid
    a=lo+(hi-lo)*0.5
    return a,a/q-lam*sigmoid(s-a),hi-lo


def cells_from_packet(packet,owner=None):
    cells=packet["cells"]
    expected=list(range(33)) if owner is None else list(range(owner,33,2))
    if [v["id"] for v in cells]!=expected:
        raise ValueError("cell IDs or owner partition differ")
    decoded=[]
    for cell in cells:
        q,s=float.fromhex(cell["q_hex"]),float.fromhex(cell["s_hex"])
        if not (q>0 and math.isfinite(q) and math.isfinite(s)):
            raise ValueError("finite positive q and finite s required")
        decoded.append((cell["id"],q,s))
    return decoded


def evaluate(cells,lam,include_coefficients=False):
    if not math.isfinite(lam) or not 0<=lam<=1:
        raise ValueError("multiplier outside frozen bracket")
    coefficients=[]
    losses,energies,gradients,widths=[],[],[],[]
    for cell_id,q,s in cells:
        a,residual,width=local_root(q,s,lam)
        loss=softplus(s-a)
        energy=a*a/(2*q)
        if not all(math.isfinite(x) for x in (a,residual,width,loss,energy)):
            raise ValueError("nonfinite local solve")
        losses.append(loss);energies.append(energy)
        gradients.append(abs(residual));widths.append(width)
        if include_coefficients:
            coefficients.append({"id":cell_id,"a_hex":a.hex(),"loss_hex":loss.hex(),
                "gradient_hex":residual.hex(),"local_width_hex":width.hex()})
    row=[lam.hex(),math.fsum(losses).hex(),math.fsum(energies).hex(),
         max(gradients).hex(),max(widths).hex()]
    return row,coefficients


def grid(low,high):
    values=[low+(high-low)*(j/INTERVALS) for j in range(INTERVALS+1)]
    values[0],values[-1]=low,high
    if any(a>=b for a,b in zip(values,values[1:])):
        raise ValueError("grid lost strict separation")
    return values


def next_bracket(values,losses,alpha):
    if not (losses[0]>alpha and losses[-1]<=alpha):
        raise ValueError("frozen infeasible/feasible bracket failed")
    if any(a+1e-12<b for a,b in zip(losses,losses[1:])):
        raise ValueError("loss is not numerically monotone")
    selected=next(i for i,value in enumerate(losses) if value<=alpha)
    if selected==0: raise ValueError("no preceding infeasible point")
    return values[selected-1],values[selected],selected


def diagnostics(cells,coefficients,lam,alpha):
    mapping={v["id"]:float.fromhex(v["a_hex"]) for v in coefficients}
    if set(mapping)!=set(range(33)) or len(coefficients)!=33:
        raise ValueError("diagnostic coefficients incomplete or duplicated")
    losses=[];energies=[];residuals=[];weighted=[]
    for cell_id,q,s in cells:
        a=mapping[cell_id]
        if not math.isfinite(a) or a<0: raise ValueError("invalid coefficient")
        residual=a/q-lam*sigmoid(s-a)
        losses.append(softplus(s-a));energies.append(a*a/(2*q))
        residuals.append(abs(residual));weighted.append(q*residual*residual)
    loss,energy=math.fsum(losses),math.fsum(energies)
    dual_lower=energy+lam*(loss-alpha)-0.5*math.fsum(weighted)
    return {"loss":loss,"energy":energy,"max_stationarity_abs":max(residuals),
        "floating_dual_lower":dual_lower,"floating_primal_dual_gap":energy-dual_lower,
        "primal_loss_at_most_alpha":loss<=alpha,"nonnegative_coefficients":True,
        "arithmetic_scope":"Ordinary binary64; no interval enclosure or exact-real rounding proof."}


def central(packet):
    cells=cells_from_packet(packet)
    alpha=float.fromhex(packet["alpha_hex"])
    if not math.isfinite(alpha) or alpha<=0: raise ValueError("invalid alpha")
    owners=[cells[0::2],cells[1::2]]
    low,high=0.0,1.0
    transcript=[]
    for round_id in range(ROUNDS):
        values=grid(low,high)
        owner_rows=[[evaluate(c,lam)[0] for lam in values] for c in owners]
        losses=[math.fsum(float.fromhex(rows[j][1]) for rows in owner_rows)
                for j in range(len(values))]
        before=[low.hex(),high.hex()]
        low,high,selected=next_bracket(values,losses,alpha)
        transcript.append({"round":round_id,"lambda_hex":[v.hex() for v in values],
            "global_loss_hex":[v.hex() for v in losses],"selected_index":selected,
            "bracket_before_hex":before,"bracket_after_hex":[low.hex(),high.hex()]})
    coefficients=[]
    final_rows=[]
    for cells_owner in owners:
        row,values=evaluate(cells_owner,high,True)
        final_rows.append(row);coefficients.extend(values)
    coefficients.sort(key=lambda item:item["id"])
    return {"mode":"central","columns":COLUMNS,"rounds":transcript,
        "final_bracket_hex":[low.hex(),high.hex()],"final_rows":final_rows,
        "coefficients":coefficients,"diagnostics":diagnostics(cells,coefficients,high,alpha),
        "global_lambda_evaluations":ROUNDS*(INTERVALS+1)+1,
        "local_bisection_steps":33*LOCAL_STEPS*(ROUNDS*(INTERVALS+1)+1)}


def owner(packet):
    owner_id=packet["owner"]
    if type(owner_id) is not int or owner_id not in (0,1):
        raise ValueError("unknown owner")
    round_id=packet["round"]
    if type(round_id) is not int or not 0<=round_id<=ROUNDS:
        raise ValueError("round outside frozen schedule")
    cells=cells_from_packet(packet,owner_id)
    values=[float.fromhex(v) for v in packet["lambda_hex"]]
    if len(values)!=(1 if round_id==ROUNDS else INTERVALS+1):
        raise ValueError("frozen batch size differs")
    if any(a>=b for a,b in zip(values,values[1:])):
        raise ValueError("multiplier grid is not strict")
    rows=[];coefficients=[]
    for lam in values:
        row,coeff=evaluate(cells,lam,round_id==ROUNDS)
        rows.append(row)
        if coeff: coefficients=coeff
    return {"mode":"owner","owner":owner_id,"round":round_id,
        "cell_ids":[v[0] for v in cells],"columns":COLUMNS,"rows":rows,
        "coefficients":coefficients,
        "local_bisection_steps":len(cells)*len(values)*LOCAL_STEPS}


def source_bytes():
    original=getattr(sys,"orig_argv",[])
    if "-c" in original:
        return original[original.index("-c")+1].encode("utf-8")
    return Path(__file__).read_bytes()


def write_new(path,data):
    with path.open("xb") as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())


def main():
    started,cpu=time.perf_counter(),time.process_time()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-relative",required=True)
    args=parser.parse_args()
    rel=Path(args.output_relative)
    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        raise ValueError("contained home-relative task output required")
    out=Path.home()/rel
    out.mkdir(parents=True,exist_ok=False)
    raw=sys.stdin.buffer.read(65537)
    write_new(out/"INPUT.json",raw)
    result={"schema":"pft.local-field.dual-worker.v1","completed":False,
        "input_sha256":sha(raw),"worker_source_sha256":sha(source_bytes()),
        "python":platform.python_version(),"architecture":platform.machine(),
        "model_calls":0,"third_panel_reads":0,"actual_candidate_changes":0}
    failure=None
    try:
        if sys.version_info<(3,10): raise ValueError("Python >=3.10 required")
        if len(raw)>65536: raise ValueError("packet exceeds 64 KiB")
        packet=json.loads(raw)
        if packet["worker_source_sha256"]!=result["worker_source_sha256"]:
            raise ValueError("executed source identity differs")
        result["protocol_sha256"]=packet["protocol_sha256"]
        result["inputs_sha256"]=packet["inputs_sha256"]
        if packet["mode"]=="owner": result.update(owner(packet))
        elif packet["mode"]=="central": result.update(central(packet))
        else: raise ValueError("unknown mode")
        result["completed"]=True
    except Exception as error:
        failure=error
        result["failure"]={"type":type(error).__name__,"message":str(error)}
    result.update(wall_seconds=time.perf_counter()-started,
        cpu_seconds=time.process_time()-cpu,input_payload_bytes=len(raw),
        worker_source_bytes=len(source_bytes()))
    payload=(json.dumps(result,separators=(",",":"),allow_nan=False)+"\n").encode()
    write_new(out/"RESULTS.json",payload)
    completion={"completed":result["completed"],"results_sha256":sha(payload),
        "result_payload_bytes":len(payload),"input_sha256":sha(raw)}
    write_new(out/"COMPLETION.json",(json.dumps(completion)+"\n").encode())
    if result.get("mode")=="central":
        print(json.dumps(completion,separators=(",",":")))
    else:
        sys.stdout.buffer.write(payload);sys.stdout.buffer.flush()
    return 1 if failure is not None else 0

if __name__=="__main__":
    sys.dont_write_bytecode=True
    raise SystemExit(main())
