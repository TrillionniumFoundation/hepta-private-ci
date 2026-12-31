"""Qualify compiled heads on retained native-bank states and a cold process."""
import argparse
from dataclasses import replace
from datetime import datetime,timezone
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import time
import numpy as np
from ..numeric_bank_native_20261231.binding import BoundNumericBank,NativeBankState
from ..ndu_alpha_20261231.compiler import compile_head
from .binding import BoundNDUHead,runtime_identity
from .raw import NativeAlpha,Q24,Q30
from .qualify import save,capture,retain


def sha(raw):return hashlib.sha256(raw).hexdigest()


def frozen_states(root,bank):
    original=root/"evidence/numeric-bank-native-run01"
    traces=json.loads((original/"TRACES.json").read_text())["dyadic_static_spike.npz"]
    calls=json.loads((original/"NATIVE_CALLS.json").read_text())
    payloads=json.loads((original/"MAIN_BUFFER_PAYLOADS.json").read_text())["payloads"]
    actual={c["after"]["sha256"] for c in calls}
    states={0:bank.initial()}
    for cursor in (1,8,16,32,64):
        row=traces[cursor-1];raw=bytes.fromhex(row["state_hex"])
        assert row["cursor"]==cursor and sha(raw) in actual and payloads[sha(raw)]==raw.hex()
        state=NativeBankState(bank.model_id,bank.weights_id,bank.config_id,bank.runtime_id,raw)
        bank.validate(state);states[cursor]=state
    return states


def exact_check(bound,state,horizon,result):
    k,cursor=struct.unpack_from("<II",state.payload,4)
    q=struct.unpack_from("<"+"I"*(2*k),state.payload,12)
    table=("genesis" if cursor==0 else "ordinary")+"_"+str(horizon)
    weights=bound.head.weights[table]
    values=[sum(F.from_float(float(a))*F(b,sum(q)) for a,b in zip(row,q)) for row in weights]
    chosen=max(range(len(values)),key=lambda i:values[i])
    assert chosen==result["selected_row"] and str(values[chosen])==result["value_fraction"]
    assert result["state_payload_sha256"]==sha(state.payload)
    assert not result["state_was_modified"] and not result["external_action_executed"]


def source_hashes():
    p=Path(__file__).parent
    rows={str(f.relative_to(p.parent.parent.parent)):sha(f.read_bytes()) for f in p.iterdir() if f.suffix in (".py",".hepta")}
    for name in ("ndu_alpha_20261231/compiler.py","ndu_alpha_20261231/model.py","numeric_bank_native_20261231/binding.py",
            "numeric_belief_20261231/model.py","numeric_belief_native_20261231/hia_loader.py",
            "numeric_belief_native_20261231/native_f32_patch_adapter.py","regime_belief_native_20261231/native_regime.py"):
        f=p.parent/name;rows[str(f.relative_to(p.parent.parent.parent))]=sha(f.read_bytes())
    return rows


def cold(hepta,output,work):
    protocol=json.loads((output/"PROTOCOL.json").read_text())
    bank=BoundNumericBank((output/"belief.npz").read_bytes(),protocol["bank_runtime"])
    state=bank.restore((output/"state_64.json").read_bytes())
    with NativeAlpha(hepta,work) as native:
        runtime,_=runtime_identity(native)
        assert runtime==json.loads((output/"RUNTIME.json").read_text())["runtime_id"]
        bound=BoundNDUHead((output/"head.npz").read_bytes(),bank,runtime)
        result,_=bound.query(native,state,2);exact_check(bound,state,2,result)
        calls,payloads=native.calls,capture(native)
    retain(work,output/"native_cold")
    save(output/"COLD_RESULT.json",dict(decision=result,calls=calls,owned_native_calls=len(calls)))
    save(output/"COLD_PAYLOADS.json",payloads)
    print(json.dumps(dict(status="passed",calls=len(calls))),flush=True)


def run(hepta,head_path,head_sha,output,work):
    root=Path(__file__).resolve().parents[3]
    output.mkdir(parents=True,exist_ok=False)
    started=time.monotonic()
    pin=subprocess.check_output(["git","-C",str(hepta),"rev-parse","HEAD"],text=True).strip()
    if pin!="4959d90065628ef211531e7272e74d4f980d11b3":raise ValueError("fixed HIA compiler required")
    original=root/"evidence/numeric-bank-native-run01"
    belief=(original/"dyadic_static_spike.npz").read_bytes()
    if sha(belief)!="377d21750d76ea04e1ac6e82856f2210d4d58d8ae8d402005fd8d161df71d278":raise ValueError("frozen dense64 bank required")
    bank_runtime=json.loads((original/"RUNTIME.json").read_text())["runtime_id"]
    bank=BoundNumericBank(belief,bank_runtime)
    main_weights=head_path.read_bytes()
    if sha(main_weights)!=head_sha:raise ValueError("actual frozen head bytes required")
    admitted=BoundNDUHead(main_weights,bank,"0"*64)
    head=admitted.head
    if (head.horizon!=2 or not np.array_equal(head.weights["utility"],np.eye(2,dtype="<f4"))
            or not np.array_equal(head.weights["action_cost"],np.zeros(2,dtype="<f4"))
            or not np.array_equal(head.weights["observation_cost"],np.array([1/64],dtype="<f4"))
            or not np.array_equal(head.weights["discount"],np.ones(1,dtype="<f4"))):
        raise ValueError("fixed directly authored objective profile required")
    costly,cost_meta=compile_head(bank.model,np.eye(2,dtype="<f4"),np.zeros(2,dtype="<f4"),
        np.ones(1,dtype="<f4"),np.ones(1,dtype="<f4"),horizon=2)
    states=frozen_states(root,bank)
    (output/"belief.npz").write_bytes(belief)
    (output/"head.npz").write_bytes(main_weights)
    (output/"costly_head.npz").write_bytes(costly)
    for cursor,state in states.items():(output/("state_"+str(cursor)+".json")).write_bytes(bank.checkpoint(state))
    before=source_hashes()
    protocol=dict(schema="hepta.ndu-native-binding-qualification.v1",frozen_utc=datetime.now(timezone.utc).isoformat(),
        head_sha256=head_sha,head_id=head.identity,costly_head_sha256=sha(costly),costly_head_id=cost_meta["identity"],
        belief_sha256=sha(belief),bank_runtime=bank_runtime,hepta_head=pin,sources=before,
        retained_native_state_cursors=list(states),horizons=[0,1,2],planned_main_calls=19,planned_cold_calls=1,
        source_trace_sha256=sha((original/"TRACES.json").read_bytes()),
        source_native_call_log_sha256=sha((original/"NATIVE_CALLS.json").read_bytes()),
        planned_control_edit="same belief; observation cost 1/64 to1; recompile all alpha weights",
        scientific_samples=0,new_filter_calls=0,gradient_steps=0,optimizer_steps=0,production_adoption=False)
    save(output/"PROTOCOL.json",protocol)
    unit=subprocess.run([sys.executable,"-B","-m","unittest","tools.hcsn.ndu_alpha_native_20261231.test_binding","-v"],
        cwd=root,text=True,capture_output=True)
    (output/"unit.stdout").write_text(unit.stdout);(output/"unit.stderr").write_text(unit.stderr)
    if unit.returncode:raise RuntimeError("native head admission tests failed")
    checks=[]
    with NativeAlpha(hepta,work/"main") as native:
        runtime,record=runtime_identity(native)
        save(output/"RUNTIME.json",dict(runtime_id=runtime,record=record))
        bound=BoundNDUHead(main_weights,bank,runtime)
        costly_bound=BoundNDUHead(costly,bank,runtime)
        try:
            for cursor,state in states.items():
                unchanged=bank.checkpoint(state)
                for horizon in (0,1,2):
                    decision,_=bound.query(native,state,horizon)
                    exact_check(bound,state,horizon,decision)
                    assert bank.checkpoint(state)==unchanged
                    checks.append(dict(cursor=cursor,horizon=horizon,decision=decision))
            cost_result,_=costly_bound.query(native,states[0],2)
            exact_check(costly_bound,states[0],2,cost_result)
            assert checks[2]["decision"]["kind"]=="observe" and cost_result["kind"]=="terminal"
            assert cost_result["head_id"]!=checks[2]["decision"]["head_id"]
            checks.append(dict(cursor=0,horizon=2,cost_edit=True,decision=cost_result))
            call_count=len(native.calls)
            rejections=[]
            for field in ("model_id","weights_id","config_id","runtime_id"):
                try:bound.query(native,replace(states[0],**{field:"0"*64}),2)
                except ValueError as error:rejections.append(dict(field=field,error=str(error)))
                else:raise AssertionError("stale state reached query")
            try:admitted.query(native,states[0],2)
            except ValueError as error:rejections.append(dict(field="scorer_runtime",error=str(error)))
            else:raise AssertionError("false scorer runtime accepted")
            assert len(native.calls)==call_count==19
            calls,payloads,build=list(native.calls),capture(native),native.receipt
        except BaseException:
            save(output/"FAILED_CALLS.json",native.calls);save(output/"FAILED_CHECKS.json",checks)
            save(output/"FAILED_PAYLOADS.json",capture(native));raise
    retain(work/"main",output/"native_main")
    save(output/"CALLS.json",calls);save(output/"PAYLOADS.json",payloads);save(output/"DECISIONS.json",checks)
    command=[sys.executable,"-B","-m","tools.hcsn.ndu_alpha_native_20261231.qualify_binding",
        "--cold","--hepta",str(hepta),"--output",str(output),"--work",str(work/"cold")]
    process=subprocess.run(command,cwd=root,text=True,capture_output=True,timeout=90)
    (output/"cold.stdout").write_text(process.stdout);(output/"cold.stderr").write_text(process.stderr)
    if process.returncode:raise RuntimeError("cold bound NDU qualification failed")
    cold_record=json.loads((output/"COLD_RESULT.json").read_text())
    assert cold_record["owned_native_calls"]==1 and cold_record["decision"]==checks[17]["decision"]
    assert source_hashes()==before
    closures={name:json.loads((output/("native_"+name)/"closed.json").read_text()) for name in ("main","cold")}
    assert all(x["closed"] and not x["active"] and not x["blocked"] for x in closures.values())
    result=dict(schema="hepta.ndu-native-binding-result.v1",status="passed",main_owned_calls=len(calls),
        cold_owned_calls=1,total_owned_calls=len(calls)+1,gradient_steps=0,optimizer_steps=0,
        scientific_samples=0,new_filter_calls=0,production_adoption=False,
        exact_fraction_value_and_selection_mismatches=0,admission_rejections=rejections,
        original_genesis_decision=checks[2]["decision"],cost_edited_genesis_decision=cost_result,
        head_id=head.identity,costly_head_id=cost_meta["identity"],head_sha256=head_sha,
        runtime_id=runtime,source=build["source"],image=build["native_image"],closures=closures,
        protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),sources=before,
        elapsed_seconds=time.monotonic()-started)
    save(output/"RESULT.json",result)
    print(json.dumps({k:result[k] for k in ("status","total_owned_calls","head_id","runtime_id","elapsed_seconds")}),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--cold",action="store_true")
    for name in ("hepta","output","work"):p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--head",type=Path);p.add_argument("--head-sha")
    a=p.parse_args()
    try:
        if a.cold:cold(a.hepta,a.output,a.work)
        else:run(a.hepta,a.head,a.head_sha,a.output,a.work)
    except BaseException as error:
        if a.output.is_dir():save(a.output/("COLD_FAILURE.json" if a.cold else "FAILURE.json"),dict(type=type(error).__name__,error=str(error)))
        raise
