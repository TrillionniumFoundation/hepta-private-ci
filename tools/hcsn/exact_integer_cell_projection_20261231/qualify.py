"""Freeze and execute the two-native-stage query composition on fixed states."""
import argparse
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime, timezone
from fractions import Fraction as F
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from unittest.mock import patch
import zipfile

import numpy as np

from . import binding
from ..exact_integer_projection_20261231 import cases as projection_cases
from ..exact_integer_projection_20261231 import qualify as projection_qualification

sha, save = binding.digest, projection_qualification.save
PIN = projection_qualification.PIN


def sources():
    root=Path(__file__).resolve().parents[3]
    paths=set(Path(__file__).parent.glob("*.py"))
    paths.update(Path(m.__file__) for m in binding.dependencies())
    paths.update((Path(projection_cases.__file__),Path(projection_qualification.__file__)))
    paths.update((Path(binding.projection_raw.__file__).with_name("exact_project_q30.hepta"),
                  Path(binding.legacy.integer_raw.__file__).with_name("exact_bank_step.hepta"),
                  Path(binding.legacy.alpha_raw.__file__).with_name("ndu_alpha_q30.hepta")))
    return {str(p.relative_to(root)):sha(p.read_bytes()) for p in sorted(paths)}


def prepare(capture_path, output):
    assert sha(capture_path.read_bytes())==projection_cases.CAPTURE_SHA256
    assets=("dense64.npz","reversal.npz","long.npz","dense64.head.npz","reversal.head.npz","long.head.npz",
            "dense64.state32.json","dense64.final.state.json","reversal.final.state.json","capacity.state.json",
            "long.state.json","dense64.cpu_trace.json")
    with zipfile.ZipFile(capture_path) as archive:
        old_protocol=json.loads(archive.read("PROTOCOL.json"))
        old_runtimes=json.loads(archive.read("RUNTIMES.json"))
        assert old_runtimes["integer"]["id"]==binding.QUALIFIED_BANK_RUNTIME
        for name in assets:(output/name).write_bytes(archive.read(name))
        source_costly=archive.read("costly_head.npz")
        save(output/"SOURCE_RUNTIMES.json",old_runtimes)
    specs={name:{key:old_protocol["profiles"][name][key] for key in
                  ("limbs","max_steps","model_id","weights_sha256","config_id","budget_id")}
           for name in ("dense64","reversal")}
    specs["capacity"]=dict(limbs=2,max_steps=4,weights_file="reversal.npz",head_file="reversal.head.npz")
    specs["max-step"]=dict(limbs=50,max_steps=1,weights_file="reversal.npz",head_file="reversal.head.npz")
    specs["long"]=dict(limbs=1023,max_steps=1023,weights_file="long.npz",head_file="long.head.npz")
    banks={}
    for name,spec in specs.items():
        spec.setdefault("weights_file",name+".npz")
        spec.setdefault("head_file",name+".head.npz")
        bank=binding.BoundExactBank((output/spec["weights_file"]).read_bytes(),binding.QUALIFIED_BANK_RUNTIME,
                                    spec["limbs"],spec["max_steps"])
        for key in ("model_id","weights_id","config_id","budget_id"):
            known=spec.get("weights_sha256" if key=="weights_id" else key)
            assert known is None or known==getattr(bank,key)
            spec[key]=getattr(bank,key)
        banks[name]=bank
    states={"dense64/0":banks["dense64"].initial()}
    origins={"dense64/0":dict(kind="complete stored prior; no inferred history")}
    for item in projection_cases.retained(capture_path):
        if item["name"]=="closed-form-long-state":
            profile,key="long","long/1023"
        else:
            profile=item["origin"]["profile"]
            key=profile+"/"+str(item["origin"]["cursor"])
        state=replace(banks[profile].initial(),payload=bytes.fromhex(item["input_hex"]))
        banks[profile].validate(state)
        states[key],origins[key]=state,item["origin"]
    for filename,key in (("dense64.state32.json","dense64/32"),("dense64.final.state.json","dense64/64"),
                          ("reversal.final.state.json","reversal/49"),("capacity.state.json","capacity/2"),
                          ("long.state.json","long/1023")):
        assert banks[key.split("/")[0]].restore((output/filename).read_bytes())==states[key]
    max_bank=banks["max-step"]
    code,envelope=binding.legacy.codec.reference_step(max_bank.config,
        binding.legacy.codec.envelope(max_bank.genesis),1)
    assert code==0
    states["max-step/1"]=replace(max_bank.initial(),payload=envelope[:len(max_bank.genesis)])
    origins["max-step/1"]=dict(kind="expected fixture frozen before one fresh native recurrence",observation=1)
    base=binding.legacy.alpha_model.NDUHead((output/"dense64.head.npz").read_bytes(),banks["dense64"].model)
    authored,_=binding.legacy.compiler.compile_head(banks["dense64"].model,
        base.weights["utility"].copy(),base.weights["action_cost"].copy(),np.array([1],dtype="<f4"),
        base.weights["discount"].copy(),base.horizon)
    assert authored==source_costly
    assert sha(authored)=="bd6e35374dab199b507f447d4d58225023fdfd18110c16605194d78fccc20ff3"
    (output/"costly.head.npz").write_bytes(authored)
    edited=binding.legacy.alpha_model.NDUHead(authored,banks["dense64"].model)
    changed=0;delta=F(0);words=0
    for name,array in base.weights.items():
        if array.dtype==np.dtype("<f4"):
            for a,b in zip(array.ravel(),edited.weights[name].ravel()):
                words+=1;changed+=int(a.tobytes()!=b.tobytes())
                delta+=(F.from_float(float(a))-F.from_float(float(b)))**2
    edit=dict(schema="hepta.direct-objective-edit-fixture.v1",base_head=base.identity,edited_head=edited.identity,
        base_archive=sha((output/"dense64.head.npz").read_bytes()),edited_archive=sha(authored),
        authored_gene="stored F32 observation cost",before="1/64",after="1",
        method="exact Bellman semantic compilation; no fitting or gradient",f32_words=words,
        changed_f32_words=changed,squared_f32_delta=binding.fraction_text(delta),
        reversion="reload original complete archive; no production active-pointer or lease mutation")
    save(output/"HEAD_EDIT.json",edit)
    return banks,specs,states,origins


def schedule():
    rows=[]
    def add(name,state,horizon,head=None):rows.append(dict(name=name,state=state,horizon=horizon,head=head))
    for horizon in (0,1,2):add("dense-genesis-h"+str(horizon),"dense64/0",horizon)
    add("manual-cost-edit","dense64/0",2,"costly.head.npz")
    add("readmit-original-head","dense64/0",2,"dense64.head.npz")
    for cursor in (1,8,16,32,64):add("dense-cursor-"+str(cursor),"dense64/"+str(cursor),None if cursor==64 else 2)
    add("reversal-19-terminal","reversal/19",0)
    add("reversal-19-policy","reversal/19",2)
    add("reversal-24-policy","reversal/24",2)
    add("reversal-49-default","reversal/49",None)
    add("capacity-default","capacity/2",None)
    add("step-budget-default","max-step/1",None)
    add("closed-form-long-default","long/1023",None)
    return rows


def verify(head,state,decision):
    cursor,masses=head.bank.validate(state)
    total=sum(masses)
    q=tuple(binding.projection_raw.Q30*m//total for m in masses)
    mass=sum(q)
    epsilon=sum((abs(F(m,total)-F(word,mass)) for m,word in zip(masses,q)),F(0))
    matrix=head.head.weights[decision["table"]]
    projected=[sum((F.from_float(float(a))*F(word,mass) for a,word in zip(row,q)),F(0)) for row in matrix]
    exact=[sum((F.from_float(float(a))*F(m,total) for a,m in zip(row,masses)),F(0)) for row in matrix]
    winner=max(range(len(matrix)),key=lambda i:projected[i])
    assert winner==decision["selected_row"] and cursor==decision["cursor"]
    assert binding.fraction_text(projected[winner])==decision["value_at_projected_belief_fraction"]
    assert binding.fraction_text(epsilon)==decision["projection_l1_error_fraction"]
    assert decision["projected_mass_units"]==mass and decision["state_payload_sha256"]==sha(state.payload)
    assert all(float(v)==0 for v in head.head.weights[decision["table"]+"_rounding"])
    low,high=map(binding.parse_fraction_text,decision["optimal_value_interval_at_exact_belief"])
    assert low<=max(exact)<=high
    assert max(exact)-exact[winner]<=binding.parse_fraction_text(decision["selected_policy_regret_bound_fraction"])
    if decision["action_stable_at_exact_belief"]:
        index=max(range(len(exact)),key=lambda i:exact[i])
        assert int(head.head.weights[decision["table"]+"_policy"][index,0])==decision["action"]
    assert not decision["state_was_modified"] and not decision["recurrent_projection_feedback"]
    assert not decision["host_projection_quotient_used"]


def actual_query(head,projection,alpha,state,horizon):
    before=head.bank.checkpoint(state)
    with patch.object(binding.legacy,"project",side_effect=AssertionError("host floor forbidden in actual query")), \
            patch.object(binding.projection_raw,"reference",side_effect=AssertionError("oracle forbidden in actual query")):
        decision,receipts=head.query(projection,alpha,state,horizon)
    assert before==head.bank.checkpoint(state)
    verify(head,state,decision)
    return decision,receipts


def closure(work):
    value=json.loads((work/"closed.json").read_text())
    assert value["closed"] and not value["active"] and not value["blocked"]
    return value


def capture_outputs(output,natives,prefix=""):
    for name,native in natives.items():
        save(output/(prefix+name.upper()+"_CALLS.json"),native.calls)
        save(output/(prefix+name.upper()+"_PAYLOADS.json"),projection_qualification.capture(native))


def cold(hepta,output,work):
    projection_qualification.check_pin(hepta)
    protocol=json.loads((output/"PROTOCOL.json").read_text())
    assert sources()==protocol["sources"]
    spec=protocol["profiles"]["dense64"]
    bank=binding.BoundExactBank((output/spec["weights_file"]).read_bytes(),binding.QUALIFIED_BANK_RUNTIME,
                              spec["limbs"],spec["max_steps"])
    state=bank.restore((output/"dense64.state32.json").read_bytes())
    with ExitStack() as stack:
        projection=stack.enter_context(binding.projection_raw.NativeProjection(hepta,work/"projection"))
        alpha=stack.enter_context(binding.legacy.alpha_raw.NativeAlpha(hepta,work/"alpha"))
        natives=dict(projection=projection,alpha=alpha)
        try:
            runtime,record=binding.runtime_identity(projection,alpha,bank)
            expected=json.loads((output/"RUNTIME.json").read_text())
            assert runtime==expected["id"] and record==expected["record"]
            head=binding.BoundProjectedNDUHead((output/"dense64.head.npz").read_bytes(),bank,runtime)
            decision,receipts=actual_query(head,projection,alpha,state,2)
            retained=next(x for x in json.loads((output/"DECISIONS.json").read_text()) if x["name"]=="dense-cursor-32")
            assert decision==retained["decision"]
        finally:capture_outputs(output,natives,"COLD_")
    for name in natives:projection_qualification.retain(work/name,output/("cold_native_"+name))
    save(output/"COLD_RESULT.json",dict(status="passed",projection_calls=1,alpha_calls=1,recurrence_calls=0,
        decision=decision,receipts=receipts,runtime_id=runtime,closures={name:closure(work/name) for name in natives}))


def preinvoke_checks(output,banks,states,projection,alpha,runtime):
    bank=banks["dense64"]
    head=binding.BoundProjectedNDUHead((output/"dense64.head.npz").read_bytes(),bank,runtime)
    state=states["dense64/32"]
    records=[]
    def reject(name,operation):
        counts=(len(projection.calls),len(alpha.calls))
        try:operation()
        except ValueError as error:records.append(dict(name=name,error=str(error),preinvoke=True))
        else:raise AssertionError("invalid composition admitted: "+name)
        assert counts==(len(projection.calls),len(alpha.calls))
    for field in ("model_id","weights_id","config_id","budget_id","runtime_id"):
        bad=replace(state,**{field:"0"*64})
        reject("state-"+field,lambda bad=bad:head.query(projection,alpha,bad,0))
    reject("combined-runtime",lambda:replace(head,runtime_id="0"*64).query(projection,alpha,state,0))
    invalid={"zero-mass":binding.legacy.codec.encode_payload([0]+[1]*127,64,66,32),
             "bad-magic":b"XXXX"+state.payload[4:],"short-extent":state.payload[:-1],
             "stale-genesis":bank.genesis[:-1]+bytes([bank.genesis[-1]^1])}
    for name,payload in invalid.items():
        bad=replace(state,payload=payload)
        reject(name,lambda bad=bad:head.query(projection,alpha,bad,0))
    cpu=binding.legacy.admission.ExactBank(bank.weights,bank.limbs,bank.max_steps)
    reject("cpu-state-type",lambda:head.query(projection,alpha,cpu.initial(),0))
    for horizon in (True,-1,3):
        reject("invalid-horizon-"+str(horizon),lambda h=horizon:head.query(projection,alpha,state,h))
    for profile,key in (("dense64","dense64/64"),("capacity","capacity/2"),("max-step","max-step/1")):
        b=banks[profile]
        filename="dense64.head.npz" if profile=="dense64" else "reversal.head.npz"
        h=binding.BoundProjectedNDUHead((output/filename).read_bytes(),b,runtime)
        reject("infeasible-"+profile,lambda h=h,key=key:h.query(projection,alpha,states[key],1))
    for component,native in (("projection",projection),("alpha",alpha)):
        for field in ("source","native_image","installation"):
            previous=native.receipt[field]
            try:
                native.receipt[field]=dict(changed_fixture=True)
                reject(component+"-"+field,lambda:head.query(projection,alpha,state,0))
            finally:native.receipt[field]=previous
    reject("head-model-mismatch",lambda:binding.BoundProjectedNDUHead((output/"reversal.head.npz").read_bytes(),bank,runtime))
    assert len(records)==24
    return records


def run(hepta,capture_path,output,work):
    started=time.monotonic()
    projection_qualification.check_pin(hepta)
    root=Path(__file__).resolve().parents[3]
    output.mkdir(parents=True,exist_ok=False)
    banks,specs,states,origins=prepare(capture_path,output)
    plan=schedule()
    assert len(plan)==17
    invalid_raw=[]
    for name,payload,code in (("raw-zero-mass",binding.projection_raw.pack_input([1,0],2,1),12),
        ("raw-invalid-magic",b"XXXX"+binding.projection_raw.pack_input([1,2],2,1)[4:],10)):
        invalid_raw.append(dict(name=name,input_hex=payload.hex(),before_hex=binding.projection_raw.pack_output(1,2,1).hex(),status=code))
    pins=sources()
    protocol=dict(schema="hepta.exact-integer-cell-projection-qualification.v1",run_id=output.name,
        frozen_utc=datetime.now(timezone.utc).isoformat(),hepta_head=PIN,sources=pins,profiles=specs,
        source_capture_sha256=projection_cases.CAPTURE_SHA256,source_bank_runtime=binding.QUALIFIED_BANK_RUNTIME,
        fixed_states={name:dict(payload_hex=s.payload.hex(),payload_sha256=sha(s.payload),origin=origins[name]) for name,s in states.items()},
        query_schedule=plan,cold=dict(state="dense64/32",horizon=2,actual_projection_calls=1,actual_alpha_calls=1),
        raw_projection_rejections=invalid_raw,planned_preinvoke_rejections=24,
        planned_main_projection_calls=19,planned_main_alpha_calls=17,planned_main_recurrence_calls=2,
        planned_cold_projection_calls=1,planned_cold_alpha_calls=1,planned_total_owned_calls=40,
        planned_unit_tests=11,default_route="HIA EIS1 projection then HIA alpha; no host floor quotient",
        independent_check="direct integer division and full Fraction alpha dot products after each actual query",
        continuation="one new dense64 32-to-33 recurrence after readout, plus one fresh max-step=1 observation",
        cost_edit=json.loads((output/"HEAD_EDIT.json").read_text()),
        adopted_model=False,external_actions=False,new_scientific_samples=0,gradient_steps=0,optimizer_steps=0,
        lineage="same existing R2 model/config/budget/runtime for retained states; no state relabeling across implementations",
        long_state_origin="closed-form synthetic state, not 1023 native recurrence calls",
        planning_scope="independent queries; no committed episode, horizon countdown or task-return claim",
        counts_exclude_service_admission_cases=True)
    save(output/"PROTOCOL.json",protocol)
    shutil.copyfile(capture_path,output/"SOURCE_INPUT_CAPTURE.private.zip")
    for relative in pins:
        target=output/"source_snapshot"/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(root/relative,target)
    unit=subprocess.run([sys.executable,"-B","-m","unittest",__package__+".test_binding","-v"],
        cwd=root,text=True,capture_output=True,timeout=60)
    (output/"unit.stdout").write_text(unit.stdout)
    (output/"unit.stderr").write_text(unit.stderr)
    assert unit.returncode==0,unit.stderr
    decisions,continuations,rejections,raw_checks=[],[],[],[]
    with ExitStack() as stack:
        projection=stack.enter_context(binding.projection_raw.NativeProjection(hepta,work/"projection"))
        alpha=stack.enter_context(binding.legacy.alpha_raw.NativeAlpha(hepta,work/"alpha"))
        integer=stack.enter_context(binding.legacy.integer_raw.NativeExactBank(hepta,work/"integer"))
        natives=dict(projection=projection,alpha=alpha,integer=integer)
        try:
            assert binding.legacy.runtime_identity(integer,"integer-recurrence")[0]==binding.QUALIFIED_BANK_RUNTIME
            runtime,record=binding.runtime_identity(projection,alpha,banks["dense64"])
            save(output/"RUNTIME.json",dict(id=runtime,record=record))
            state,evidence,receipt=banks["max-step"].step(integer,1)
            assert state==states["max-step/1"]
            states["max-step/1"]=state
            continuations.append(dict(kind="fresh-one-step-budget",state_sha256=sha(state.payload),
                evidence=binding.fraction_text(evidence),receipt=receipt))
            (output/"max-step.state1.json").write_bytes(banks["max-step"].checkpoint(state))
            for item in plan:
                state=states[item["state"]]
                profile=item["state"].split("/")[0]
                weights=(output/(item["head"] or specs[profile]["head_file"])).read_bytes()
                head=binding.BoundProjectedNDUHead(weights,banks[profile],runtime)
                decision,receipts=actual_query(head,projection,alpha,state,item["horizon"])
                decisions.append(dict(name=item["name"],state=item["state"],decision=decision,receipts=receipts))
                if item["name"]=="dense-cursor-32":
                    before=banks[profile].checkpoint(state)
                    expected=json.loads((output/"dense64.cpu_trace.json").read_text())[32]
                    proposed,evidence,receipt=banks[profile].step(integer,expected["observation"],state)
                    assert before==banks[profile].checkpoint(state)
                    assert proposed.payload.hex()==expected["payload_hex"]
                    assert binding.fraction_text(evidence)==expected["conditional_evidence"]
                    continuations.append(dict(kind="exact-state-continues-after-native-query",before_sha256=sha(state.payload),
                        after_sha256=sha(proposed.payload),observation=expected["observation"],
                        evidence=binding.fraction_text(evidence),receipt=receipt))
                    (output/"dense64.continued33.json").write_bytes(banks[profile].checkpoint(proposed))
            byname={x["name"]:x["decision"] for x in decisions}
            assert [byname[n]["kind"] for n in ("dense-genesis-h2","manual-cost-edit","readmit-original-head")]==["observe","terminal","observe"]
            assert byname["dense-genesis-h2"]==byname["readmit-original-head"]
            assert byname["dense-genesis-h2"]["value_at_projected_belief_fraction"]=="47/64"
            assert byname["manual-cost-edit"]["value_at_projected_belief_fraction"]=="1/2"
            for name in ("capacity-default","step-budget-default","dense-cursor-64","reversal-49-default","closed-form-long-default"):
                assert byname[name]["remaining_horizon"]==0 and byname[name]["kind"]=="terminal"
            rejections=preinvoke_checks(output,banks,states,projection,alpha,runtime)
            for item in invalid_raw:
                payload,before=bytes.fromhex(item["input_hex"]),bytes.fromhex(item["before_hex"])
                count=len(alpha.calls)
                code,after,_=projection.project(payload,before,"composite/"+item["name"])
                assert code==item["status"] and after==before and len(alpha.calls)==count
                raw_checks.append(dict(name=item["name"],status=code,output_unchanged=True,alpha_calls=0))
            assert (len(projection.calls),len(alpha.calls),len(integer.calls))==(19,17,2)
        finally:
            capture_outputs(output,natives)
            save(output/"DECISIONS.json",decisions)
            save(output/"CONTINUATIONS.json",continuations)
            save(output/"REJECTIONS.json",rejections)
            save(output/"RAW_REJECTIONS.json",raw_checks)
    for name in natives:projection_qualification.retain(work/name,output/("native_"+name))
    closures={name:closure(work/name) for name in natives}
    child=subprocess.run([sys.executable,"-B","-m",__package__+".qualify","--cold",
        "--hepta",str(hepta),"--capture",str(capture_path),"--output",str(output),"--work",str(work)+"-cold"],
        cwd=root,text=True,capture_output=True,timeout=180)
    (output/"cold.stdout").write_text(child.stdout)
    (output/"cold.stderr").write_text(child.stderr)
    assert child.returncode==0,child.stderr
    assert sources()==pins
    projection_qualification.check_pin(hepta)
    result=dict(schema="hepta.exact-integer-cell-projection-result.v1",status="passed",run_id=output.name,
        completed_utc=datetime.now(timezone.utc).isoformat(),protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        runtime_id=runtime,owned_native_calls=40,projection_calls=20,alpha_calls=18,recurrence_calls=2,
        valid_pipeline_decisions=18,raw_projection_rejections=2,preinvoke_rejections=len(rejections),unit_tests=11,
        source_state_oracle_mismatches=0,projection_quotient_mismatches=0,decision_interval_failures=0,
        recurrent_state_changes_from_query=0,host_projection_quotient_used=False,cold_owned_calls=2,
        source_and_images={name:dict(source=native.receipt["source"],image=native.receipt["native_image"]) for name,native in natives.items()},
        closures=closures,elapsed_seconds=time.monotonic()-started,new_scientific_samples=0,
        gradient_steps=0,optimizer_steps=0,production_adoption=False,
        scope="independent native projection/alpha queries; existing exact-state identity retained; no episode-return claim")
    save(output/"RESULT.json",result)
    save(output/"FROZEN.json",{str(p.relative_to(output)):dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes()))
        for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps(result),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("hepta","capture","output","work"):parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--cold",action="store_true")
    args=parser.parse_args()
    try:
        cold(args.hepta,args.output,args.work) if args.cold else run(args.hepta,args.capture,args.output,args.work)
    except BaseException as error:
        if args.output.is_dir():
            save(args.output/("COLD_FAILURE.json" if args.cold else "FAILURE.json"),dict(type=type(error).__name__,error=str(error)))
        raise
