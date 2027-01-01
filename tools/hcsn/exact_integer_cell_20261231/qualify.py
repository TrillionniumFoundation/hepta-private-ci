"""Freeze and execute the typed exact-state / temporary-readout composition."""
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

import numpy as np

from . import binding
from ..exact_integer_belief_20261231 import model as cpu, oracle
from ..exact_integer_native_20261231 import qualify as raw_qualification
from ..ndu_alpha_20261231.compiler import compile_head

save, sha = raw_qualification.save, raw_qualification.sha


def sources():
    root = Path(__file__).resolve().parents[3]
    paths = set(Path(__file__).parent.glob("*.py"))
    modules = (binding.codec,binding.admission,binding.admission.floating,binding.integer_raw,
               binding.compiler,binding.alpha_model,binding.alpha_raw,binding.hia_loader,
               binding.native_f32_patch_adapter,oracle,raw_qualification)
    paths.update(Path(module.__file__) for module in modules)
    paths.add(Path(binding.integer_raw.__file__).with_name("exact_bank_step.hepta"))
    paths.add(Path(binding.alpha_raw.__file__).with_name("ndu_alpha_q30.hepta"))
    return {str(path.relative_to(root)):sha(path.read_bytes()) for path in sorted(paths)}


def exact_check(head,state,decision):
    cursor,masses = head.bank.validate(state)
    weights = head.head.weights[decision["table"]]
    words,error,bound = binding.project(masses)
    projected = [sum((F.from_float(float(a))*F(q,sum(words)) for a,q in zip(row,words)),F(0)) for row in weights]
    true = [sum((F.from_float(float(a))*F(m,sum(masses)) for a,m in zip(row,masses)),F(0)) for row in weights]
    selected = max(range(len(projected)),key=lambda j:projected[j])
    assert selected == decision["selected_row"]
    assert binding.fraction_text(projected[selected]) == decision["value_at_projected_belief_fraction"]
    assert decision["projection_l1_error_fraction"] == binding.fraction_text(error)
    assert decision["projection_l1_bound_fraction"] == binding.fraction_text(bound)
    assert all(float(x) == 0 for x in head.head.weights[decision["table"]+"_rounding"])
    lower,upper = map(binding.parse_fraction_text,decision["optimal_value_interval_at_exact_belief"])
    assert lower <= max(true) <= upper
    assert max(true)-true[selected] <= binding.parse_fraction_text(decision["selected_policy_regret_bound_fraction"])
    if decision["action_stable_at_exact_belief"]:
        true_best = max(range(len(true)),key=lambda j:true[j])
        assert decision["action"] == int(head.head.weights[decision["table"]+"_policy"][true_best,0])
    assert cursor == decision["cursor"] and decision["state_payload_sha256"] == sha(state.payload)
    assert not decision["state_was_modified"] and not decision["recurrent_projection_feedback"]


def closure(work):
    value = json.loads((work/"closed.json").read_text())
    assert value["closed"] and not value["active"] and not value["blocked"]
    return value


def cold(hepta,output,work):
    protocol = json.loads((output/"PROTOCOL.json").read_text())
    assert sources() == protocol["sources"]
    runtimes = json.loads((output/"RUNTIMES.json").read_text())
    spec = protocol["profiles"]["dense64"]
    bank = binding.BoundExactBank((output/"dense64.npz").read_bytes(),runtimes["integer"]["id"],spec["limbs"],spec["max_steps"])
    state = bank.restore((output/"dense64.state32.json").read_bytes())
    expected = json.loads((output/"dense64.cpu_trace.json").read_text())[32]
    with ExitStack() as stack:
        recurrence = stack.enter_context(binding.integer_raw.NativeExactBank(hepta,work/"integer"))
        scorer = stack.enter_context(binding.alpha_raw.NativeAlpha(hepta,work/"alpha"))
        assert binding.runtime_identity(recurrence,"integer-recurrence")[0] == runtimes["integer"]["id"]
        assert binding.runtime_identity(scorer,"alpha-readout")[0] == runtimes["alpha"]["id"]
        try:
            proposed,evidence,_ = bank.step(recurrence,expected["observation"],state)
            assert proposed.payload.hex() == expected["payload_hex"]
            assert str(evidence) == expected["conditional_evidence"]
            head = binding.BoundExactNDUHead((output/"dense64.head.npz").read_bytes(),bank,runtimes["alpha"]["id"])
            decision,_ = head.query(scorer,proposed,2)
            exact_check(head,proposed,decision)
            (output/"cold.state33.json").write_bytes(bank.checkpoint(proposed))
        finally:
            for name,native in (("integer",recurrence),("alpha",scorer)):
                save(output/("COLD_"+name.upper()+"_CALLS.json"),native.calls)
                save(output/("COLD_"+name.upper()+"_PAYLOADS.json"),raw_qualification.capture(native))
    for name in ("integer","alpha"):
        raw_qualification.retain(work/name,output/("cold_native_"+name))
    save(output/"COLD_RESULT.json",dict(status="passed",owned_native_calls=2,decision=decision,
        source_cursor=32,final_cursor=33,evidence=str(evidence),
        closures={name:closure(work/name) for name in ("integer","alpha")}))


def run(hepta,cpu_dir,heads,output,work):
    output.mkdir(parents=True,exist_ok=False)
    started = time.monotonic()
    root = Path(__file__).resolve().parents[3]
    assert subprocess.check_output(["git","-C",str(hepta),"rev-parse","HEAD"],text=True).strip() == raw_qualification.PIN
    cpu_protocol = json.loads((cpu_dir/"PROTOCOL.json").read_text())
    for path,digest in cpu_protocol["sources"].items():
        assert sha((root/path).read_bytes()) == digest
    plans,traces = {},{}
    for name in ("dense64","reversal"):
        spec = cpu_protocol["profiles"][name]
        weights = (cpu_dir/(name+".npz")).read_bytes()
        admitted = cpu.ExactBank(weights,spec["limbs"],spec["max_steps"])
        assert admitted.weights_id == spec["weights_sha256"]
        (output/(name+".npz")).write_bytes(weights)
        if name == "dense64":
            head_weights = (heads/"head.npz").read_bytes()
            assert sha(head_weights) == "3eb67c63172957d69584c9463d8d7e45acadb221c9e48c539db46c4dbcfc2214"
            schedule = {cursor:[0,1,2] for cursor in (0,1,8,16,32,64)}
        else:
            head_weights,_ = compile_head(admitted.model,np.eye(2,dtype="<f4"),np.zeros(2,dtype="<f4"),
                                         np.array([1/64],dtype="<f4"),np.ones(1,dtype="<f4"),2)
            schedule = {cursor:[0,2] for cursor in (0,19,49)}
        (output/(name+".head.npz")).write_bytes(head_weights)
        trace_raw = (cpu_dir/(name+".trace.json")).read_bytes()
        (output/(name+".cpu_trace.json")).write_bytes(trace_raw)
        traces[name] = json.loads(trace_raw)
        plans[name] = dict(spec,head_sha256=sha(head_weights),trace_sha256=sha(trace_raw),query_schedule=schedule)
    costly = (heads/"costly_head.npz").read_bytes()
    assert sha(costly) == "bd6e35374dab199b507f447d4d58225023fdfd18110c16605194d78fccc20ff3"
    (output/"costly_head.npz").write_bytes(costly)
    d=binding.codec.D
    long_model=cpu.floating.Belief(np.ones((1,2),dtype="<f4"),np.eye(2,dtype="<f4")[None,:,:],
        np.array([[[1/d,(d-1)/d],[(d-1)/d,1/d]]],dtype="<f4"),np.eye(2,dtype="<f4"))
    long_weights=long_model.dumps()
    long_head,_=compile_head(long_model,np.eye(2,dtype="<f4"),np.zeros(2,dtype="<f4"),
        np.array([1/64],dtype="<f4"),np.ones(1,dtype="<f4"),0)
    (output/"long.npz").write_bytes(long_weights)
    (output/"long.head.npz").write_bytes(long_head)
    pins = sources()
    protocol = dict(schema="hepta.exact-integer-cell-qualification.v1",frozen_utc=datetime.now(timezone.utc).isoformat(),
        sources=pins,hepta_head=raw_qualification.PIN,profiles=plans,costly_head_sha256=sha(costly),
        cpu_protocol_sha256=sha((cpu_dir/"PROTOCOL.json").read_bytes()),
        planned_main_recurrence_calls=116,planned_main_readout_calls=24,planned_cold_calls=2,
        planned_total_owned_calls=142,planned_focused_tests=10,
        planning_repairs="default feasible horizon; explicit excess rejected; worst-branch bit bound",
        serialization="local bounded decimal rational codec; global interpreter limits unchanged",
        additional_frozen_cases=dict(capacity=dict(limbs=2,max_steps=4,observations=[1,-1],rejected_next=1),
            long_readout=dict(limbs=1023,max_steps=1023,cursor=1023,p_q16=65535,h_q16=0,
                weights_sha256=sha(long_weights),head_sha256=sha(long_head),
                masses_formula="[65535**1023 * 65536**1022, 65536**1022]",
                origin="closed-form synthetic exact state, not 1023 native updates")),
        native_state_origin="fresh native execution from exact genesis; no relabeling of old CPU or Q30 checkpoints",
        readout_projection="host exact integer division; query only; never recurrent feedback",
        independent_reference="previously frozen CPU payloads and direct Fraction alpha values",
        scientific_samples=0,gradient_steps=0,optimizer_steps=0,production_adoption=False)
    save(output/"PROTOCOL.json",protocol)
    unit = subprocess.run([sys.executable,"-B","-m","unittest","tools.hcsn.exact_integer_cell_20261231.test_binding","-v"],
                          cwd=root,text=True,capture_output=True)
    (output/"unit.stdout").write_text(unit.stdout)
    (output/"unit.stderr").write_text(unit.stderr)
    assert unit.returncode == 0,unit.stderr
    decisions,history,rejections,edge_checks = [],{},[],[]
    with ExitStack() as stack:
        recurrence = stack.enter_context(binding.integer_raw.NativeExactBank(hepta,work/"integer"))
        scorer = stack.enter_context(binding.alpha_raw.NativeAlpha(hepta,work/"alpha"))
        integer_id,integer_record = binding.runtime_identity(recurrence,"integer-recurrence")
        alpha_id,alpha_record = binding.runtime_identity(scorer,"alpha-readout")
        save(output/"RUNTIMES.json",dict(integer=dict(id=integer_id,record=integer_record),alpha=dict(id=alpha_id,record=alpha_record)))
        try:
            for name,spec in plans.items():
                bank = binding.BoundExactBank((output/(name+".npz")).read_bytes(),integer_id,spec["limbs"],spec["max_steps"])
                head = binding.BoundExactNDUHead((output/(name+".head.npz")).read_bytes(),bank,alpha_id)
                state,rows = bank.initial(),[]
                schedule = spec["query_schedule"]
                for cursor in range(spec["max_steps"]+1):
                    if cursor:
                        expected = traces[name][cursor-1]
                        before = bank.checkpoint(state)
                        proposed,evidence,_ = bank.step(recurrence,expected["observation"],state)
                        assert before == bank.checkpoint(state)
                        assert proposed.payload.hex() == expected["payload_hex"]
                        assert str(evidence) == expected["conditional_evidence"]
                        state = proposed
                        rows.append(dict(cursor=cursor,payload_sha256=sha(state.payload),conditional_evidence=str(evidence)))
                    if name == "dense64" and cursor == 32:
                        (output/"dense64.state32.json").write_bytes(bank.checkpoint(state))
                    for horizon in schedule.get(cursor,[]):
                        before = bank.checkpoint(state)
                        if horizon>bank.available_observations(state,head.head.horizon):
                            count=len(scorer.calls)
                            try:head.query(scorer,state,horizon)
                            except ValueError as error:
                                rejections.append(dict(profile=name,field="policy_horizon",cursor=cursor,horizon=horizon,error=str(error)))
                            else:raise AssertionError("infeasible explicit observation plan accepted")
                            assert len(scorer.calls)==count and bank.checkpoint(state)==before
                            continue
                        requested=None if cursor==spec["max_steps"] and horizon==0 else horizon
                        decision,_ = head.query(scorer,state,requested)
                        exact_check(head,state,decision)
                        assert before == bank.checkpoint(state)
                        decisions.append(dict(profile=name,decision=decision))
                    if name == "dense64" and cursor == 0:
                        costly_head = binding.BoundExactNDUHead(costly,bank,alpha_id)
                        decision,_ = costly_head.query(scorer,state,2)
                        exact_check(costly_head,state,decision)
                        assert decisions[2]["decision"]["kind"] == "observe" and decision["kind"] == "terminal"
                        decisions.append(dict(profile=name,cost_edit=True,decision=decision))
                history[name] = rows
                (output/(name+".final.state.json")).write_bytes(bank.checkpoint(state))
                before_calls = (len(recurrence.calls),len(scorer.calls))
                for key in ("model_id","weights_id","config_id","budget_id","runtime_id"):
                    bad = replace(state,**{key:"0"*64})
                    try:
                        head.query(scorer,bad,2)
                    except ValueError as error:
                        rejections.append(dict(profile=name,field=key,error=str(error)))
                    else:
                        raise AssertionError("altered native identity accepted")
                try:
                    bank.step(recurrence,1,state)
                except cpu.StepRejected as error:
                    assert error.status == 14
                    rejections.append(dict(profile=name,field="max_steps",status=error.status))
                else:
                    raise AssertionError("declared finite budget ignored")
                assert before_calls == (len(recurrence.calls),len(scorer.calls))
            assert len(recurrence.calls) == 113 and len(scorer.calls) == 22
            small=binding.BoundExactBank((output/"reversal.npz").read_bytes(),integer_id,2,4)
            small_head=binding.BoundExactNDUHead((output/"reversal.head.npz").read_bytes(),small,alpha_id)
            state=small.initial()
            for sign in (1,-1):state,_,_=small.step(recurrence,sign,state)
            unchanged=small.checkpoint(state)
            decision,_=small_head.query(scorer,state)
            exact_check(small_head,state,decision)
            assert decision["feasible_horizon"]==0 and decision["kind"]=="terminal"
            decisions.append(dict(profile="capacity",decision=decision))
            count=len(scorer.calls)
            try:small_head.query(scorer,state,1)
            except ValueError as error:rejections.append(dict(profile="capacity",field="policy_horizon",error=str(error)))
            else:raise AssertionError("capacity-limited policy accepted")
            assert len(scorer.calls)==count
            try:small.step(recurrence,1,state)
            except cpu.StepRejected as error:assert error.status==13
            else:raise AssertionError("capacity-limited native step accepted")
            assert small.checkpoint(state)==unchanged
            edge_checks.append(dict(case="capacity",native_rejection=13,state_unchanged=True,default_horizon=0))
            (output/"capacity.state.json").write_bytes(unchanged)
            long_bank=binding.BoundExactBank(long_weights,integer_id,1023,1023)
            factor=d**1022
            payload=binding.codec.encode_payload([65535**1023*factor,factor],1,1023,1023)
            long_state=replace(long_bank.initial(),payload=payload)
            long_bound=binding.BoundExactNDUHead(long_head,long_bank,alpha_id)
            decision,_=long_bound.query(scorer,long_state,0)
            exact_check(long_bound,long_state,decision)
            assert len(decision["projection_l1_error_fraction"])>4300
            decisions.append(dict(profile="synthetic-closed-form-long-state",decision=decision))
            (output/"long.state.json").write_bytes(long_bank.checkpoint(long_state))
            edge_checks.append(dict(case="long-fraction",native_readout_calls=1,native_history_updates=0,
                conditional_origin=protocol["additional_frozen_cases"]["long_readout"]["origin"],
                decimal_fraction_characters=len(decision["projection_l1_error_fraction"])))
            assert len(recurrence.calls) == 116 and len(scorer.calls) == 24
        finally:
            for name,native in (("integer",recurrence),("alpha",scorer)):
                save(output/(name.upper()+"_CALLS.json"),native.calls)
                save(output/(name.upper()+"_PAYLOADS.json"),raw_qualification.capture(native))
            save(output/"DECISIONS.json",decisions)
            save(output/"HISTORIES.json",history)
            save(output/"REJECTIONS.json",rejections)
            save(output/"EDGE_CHECKS.json",edge_checks)
    for name in ("integer","alpha"):
        raw_qualification.retain(work/name,output/("native_"+name))
    process = subprocess.run([sys.executable,"-B","-m",__package__+".qualify","--cold","--hepta",str(hepta),
        "--cpu",str(cpu_dir),"--heads",str(heads),"--output",str(output),"--work",str(work)+"-cold"],
        cwd=root,text=True,capture_output=True,timeout=150)
    (output/"cold.stdout").write_text(process.stdout)
    (output/"cold.stderr").write_text(process.stderr)
    assert process.returncode == 0,process.stderr
    assert sources() == pins
    result = dict(schema="hepta.exact-integer-cell-result.v1",status="passed",
        completed_utc=datetime.now(timezone.utc).isoformat(),protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        owned_native_calls=142,main_recurrence_calls=116,main_readout_calls=24,cold_calls=2,
        focused_tests=10,preinvoke_identity_and_budget_rejections=len(rejections),
        native_capacity_rejections=1,edge_checks=edge_checks,
        original_head_id=decisions[2]["decision"]["head_id"],original_genesis_decision=decisions[2]["decision"],
        edited_genesis_decision=decisions[3]["decision"],
        exact_payload_mismatches=0,conditional_evidence_mismatches=0,exact_readout_bound_failures=0,
        integer_runtime=integer_id,alpha_runtime=alpha_id,
        closures={name:closure(work/name) for name in ("integer","alpha")},
        elapsed_seconds=time.monotonic()-started,scientific_samples=0,gradient_steps=0,optimizer_steps=0,
        production_adoption=False,scope="bounded typed native recurrence plus native NDU scores with host exact readout projection")
    save(output/"RESULT.json",result)
    save(output/"FROZEN.json",{str(p.relative_to(output)):dict(bytes=p.stat().st_size,sha256=sha(p.read_bytes()))
                              for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps({key:result[key] for key in ("status","owned_native_calls","integer_runtime","alpha_runtime","elapsed_seconds")}),flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("hepta","cpu","heads","output","work"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--cold",action="store_true")
    args = parser.parse_args()
    try:
        cold(args.hepta,args.output,args.work) if args.cold else run(args.hepta,args.cpu,args.heads,args.output,args.work)
    except BaseException as error:
        if args.output.is_dir():
            save(args.output/("COLD_FAILURE.json" if args.cold else "FAILURE.json"),dict(type=type(error).__name__,error=str(error)))
        raise
