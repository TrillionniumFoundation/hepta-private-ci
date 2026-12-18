"""One actual frozen-policy FINISH0: native ordinal selection, shared owner, two paid calls."""
import argparse
import ast
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import traceback
import zipfile

from legacy_hia_runner import git, load_module, write


def execute(args):
    tick, cpu = time.perf_counter(), time.process_time()
    here, output = Path(__file__).resolve().parent, args.output.resolve()
    p = json.loads((here/"PROTOCOL.json").read_text())
    if any(output.is_relative_to(x.resolve()) for x in
           (here,args.asset_root,args.prefix_root,args.finish_root,args.equal_sources)):
        raise ValueError("A separate new result namespace is required")
    output.mkdir(parents=True,exist_ok=False)
    result = {"schema":"muni-learned-policy-native-finish-v1","complete":False,"failures":[],
              "boundary_checks":[],"source_git_blobs":p["source_git_blobs"],
              "training_steps":0,"encoder_calls":0,"clip_calls":0,"new_noise_draws":0,
              "quality_evaluated":False,"successful_policy_prepares":0,"stages":[]}
    ctx = meter = gate = budget = cursor = terminal = hia = rng = None
    arrays, hooks, completed = {}, [], {"calls":0}
    def alarm(signum,frame):
        raise TimeoutError("Registered learned-FINISH source wall budget")
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(p["runtime"]["science_seconds"])
    try:
        for name,expected in p["source_git_blobs"].items():
            if git(here/name)!=expected:
                raise ValueError("Frozen source differs: "+name)
        for name,expected in p["equal_sources_git_blobs"].items():
            if git(args.equal_sources/name)!=expected:
                raise ValueError("Final equal-NFE admission source differs")
        owner = load_module("owner",here/"owner.py")
        admission = load_module("learned_finish_admission",args.equal_sources/"admission.py")
        from schema_admission import verify_prefix_data
        write(output/"DATA_ADMISSION.json",verify_prefix_data(args.prefix_root,args.equal_sources,p))
        finish_bytes=(args.finish_root/"results/RESULT.json").read_bytes()
        if hashlib.sha256(finish_bytes).hexdigest()!=p["finish_result_sha256"]:
            raise ValueError("Original FINISH result identity differs")
        old_finish=json.loads(finish_bytes)["cases"][0]
        if (old_finish["key"],old_finish["prefix_step"],old_finish["terminal_sha256"]) != (
                p["cohort_key"],0,p["terminal_sha256"]):
            raise ValueError("Registered flat FINISH0 metadata differs")
        finish_path=args.finish_root/"results/OUTPUTS.npz"
        if hashlib.sha256(finish_path.read_bytes()).hexdigest()!=p["finish_outputs_sha256"]:
            raise ValueError("Original FINISH output file changed")
        with zipfile.ZipFile(finish_path) as archive, archive.open(p["finish_output_key"]+".npy") as stream:
            if stream.read(8)!=b"\x93NUMPY\x01\x00":
                raise ValueError("The registered NPY version1 header is required")
            length=struct.unpack("<H",stream.read(2))[0]
            if length>16384:
                raise ValueError("Unexpected NPY header size")
            header=ast.literal_eval(stream.read(length).decode("latin1"))
        if header!={"descr":"<f4","fortran_order":False,"shape":(8,768)}:
            raise ValueError("The registered original FINISH array header differs")
        write(output/"FINISH_DATA_ADMISSION.json",{"header":header,"header_only":True,
              "terminal_values_loaded":False,"model_loaded":False,
              "file_sha256":p["finish_outputs_sha256"],"member":p["finish_output_key"]+".npy"})
        from hia_choice import HiaChoice
        hia=HiaChoice(here/"muni_gate.so",p)
        write(output/"HIA_ADMISSION.json",hia.binding)
        from owned_planner import FrozenPlanner
        planner=FrozenPlanner(here/"policy_core/POLICY.json",here/"policy_core")
        alias_planner=FrozenPlanner(here/"policy_core/POLICY.json",here/"policy_core")
        ctx=admission.prepare(args.asset_root,args.prefix_root,args.finish_root,args.equal_sources)
        np,torch,Q,P=ctx["np"],ctx["torch"],ctx["Q"],ctx["P"]
        sys.path.insert(0,str(args.finish_root/"sources"))
        adapter=load_module("adapter",here/"adapter.py")
        from prefix_cursor import PrefixCursor
        model,sha=ctx["model"],adapter.array_sha
        result["runtime"]={"python":sys.version,"packages":ctx["versions"],"precision":ctx["precision"],
                           "device":"cpu","threads":torch.get_num_threads(),
                           "interop_threads":torch.get_num_interop_threads()}
        def guard():
            if (time.perf_counter()-tick>p["runtime"]["science_seconds"]
                    or resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024>p["runtime"]["memory_max_bytes"]
                    or P.check(torch,"cpu_reference")!=ctx["precision"]):
                raise RuntimeError("Time, memory or original precision admission changed")
        def pre(module,values):
            guard()
            if meter is not None and meter.calls>=2:
                raise ValueError("Exactly one paid two-call terminal branch is registered")
        def post(module,values,value):
            completed["calls"]+=1
            guard()
        hooks.append(model.register_forward_pre_hook(pre))
        meter=Q.LinearMeter(model,is_flow=True)
        hooks.append(model.register_forward_hook(post))
        gate=adapter.DecoderGate(model,meter,lambda:completed["calls"])
        rng=torch.get_rng_state().clone()
        old=ctx["prefix_result"]["cases"][0]
        if old["key"]!=p["cohort_key"]:
            raise ValueError("The same original first cohort is required")
        condition=ctx["contexts"][p["context_key"]].copy()
        noise=ctx["noises"][p["noise_key"]].copy()
        if sha(torch.from_numpy(condition))!=old["context_sha256"] or sha(torch.from_numpy(noise))!=old["initial_noise_sha256"]:
            raise ValueError("Original context/noise identity differs")
        def fresh():
            return PrefixCursor(model,ctx["space"],torch.from_numpy(condition.copy()),
                                torch.from_numpy(noise.copy()),ctx["binding"])
        cursor,alias_cursor=fresh(),fresh()
        initial=adapter.cursor_state_sha(cursor)
        binding=adapter.cursor_binding_sha(cursor)
        budget=owner.register_path(p["path_id"],cap=16,terminal_reserve=2,
                                  state_sha256=initial,binding_sha256=binding,verified_prefix_calls=0)
        token=budget.checkpoint()
        result["initial_owner"]=budget.receipt()
        arrays.update(state=cursor.state.detach().cpu().numpy().copy(),context=condition.copy(),initial_noise=noise.copy())
        write(output/"CURSOR_BINDING.json",{"binding":cursor.binding,"total_nfe_budget":cursor.total_budget,
              "step":cursor.k,"u":float(cursor.grid[cursor.k]),"checkpoint":asdict(token)})
        semantic_sha=planner.bind_initial(cursor,token,1.0)
        result["semantic_binding_sha256"]=semantic_sha
        def counts():
            return (meter.calls,completed["calls"],meter.macs,hia.entered,hia.completed)
        def rejected(name,operation):
            before,physical=budget.receipt(),counts()
            try:
                operation()
            except (ValueError,RuntimeError) as exc:
                if before!=budget.receipt() or physical!=counts():
                    raise AssertionError("A rejected plan consumed work or changed the owner")
                result["boundary_checks"].append({"case":name,"native_calls":0,"model_calls":0,
                    "owner_unchanged":True,"counts_before":physical,"counts_after":counts(),
                    "exception":type(exc).__name__,"reason":str(exc)})
            else:
                raise AssertionError("A prohibited semantic/physical reuse succeeded")
        rejected("alias_cannot_rebind_risk",lambda:alias_planner.bind_initial(alias_cursor,token,0.125))
        rejected("stale_revision_before_native",lambda:alias_planner.prepare(alias_cursor,replace(token,revision=2),noise))
        before=counts()
        plan,primary=planner.prepare(cursor,token,noise)
        result["successful_policy_prepares"]+=1
        alias_plan,alias=alias_planner.prepare(alias_cursor,token,noise)
        result["successful_policy_prepares"]+=1
        if asdict(plan)!=asdict(alias_plan) or primary!=alias or counts()!=before:
            raise AssertionError("The restored semantic alias changed the frozen decision or physical work")
        rejected("direct_to7_id_is_not_the_full_head",lambda:planner.accept_native(cursor,token,plan,2))
        decision_record={"primary":primary,"alias":alias,"counts_before":before,"counts_after":counts(),
                         "semantic_binding_sha256":semantic_sha,"owner":budget.receipt()}
        write(output/"POLICY_DECISIONS.json",decision_record)
        arguments=list(plan.native_arguments)
        for i,v in enumerate(arguments):
            low,high=(0,2**32-1) if i==2 else (-2**31,2**31-1)
            if type(v) is not int or not low<=v<=high:
                raise ValueError("No native integer truncation is admitted")
        native={"arguments":arguments,"checkpoint":asdict(token),"owner_before":budget.receipt(),
                "owner_after":None,"meter_before":counts()[:3],"complete":False,
                "decision_file_sha256":hashlib.sha256((output/"POLICY_DECISIONS.json").read_bytes()).hexdigest()}
        write(output/"NATIVE_DISPATCH.json",{"intent":True,"arguments":arguments,
                                           "decision_file_sha256":native["decision_file_sha256"]})
        hia.records.append(native)
        started=time.perf_counter()
        hia.entered+=1
        try:
            actual=int(hia.function(*arguments))
            hia.completed+=1
            native["action"]=actual
            command=planner.accept_native(cursor,token,plan,actual)
            native["command"]=command
            if command!={"kind":"terminal","target_step":None,"allowance":2,"continuation_contract":"finish_now"}:
                raise ValueError("The registered constant-FINISH policy differed; do not force another action")
            native["complete"]=True
        finally:
            native.update(owner_after=budget.receipt(),meter_after=counts()[:3],wall_seconds=time.perf_counter()-started)
        terminal=adapter.OwnedTerminal(cursor,token,meter,lambda:completed["calls"],gate)
        terminal_alias=adapter.OwnedTerminal(alias_cursor,token,meter,lambda:completed["calls"],gate)
        def validate(value):
            if sha(value)!=p["terminal_sha256"]:
                raise AssertionError("Actual FINISH0 differs from the original endpoint bytes")
        try:
            terminal.finish(validate)
        finally:
            if terminal.receipt is not None:
                result["stages"].append(terminal.receipt)
                write(output/"STAGE_finish.json",terminal.receipt)
            if terminal.last_output is not None:
                arrays["terminal"]=terminal.last_output.detach().cpu().numpy().copy()
        rejected("closed_before_native_prepare",lambda:alias_planner.prepare(alias_cursor,token,noise))
        rejected("closed_selected_plan_reuse",lambda:alias_planner.accept_native(alias_cursor,token,plan,0))
        rejected("terminal_alias_after_close",lambda:terminal_alias.finish(validate))
        arrays["state_after"]=cursor.state.detach().cpu().numpy().copy()
        if sha(cursor.state)!=old["initial_noise_sha256"]:
            raise AssertionError("FINISH mutated the accepted initial state")
        if (meter.calls,completed["calls"],meter.macs,meter.linear_calls,len(gate.routes),
                hia.entered,hia.completed,len(hia.records),len(result["boundary_checks"]))!=(2,2,1097859072,72,1,1,1,1,6):
            raise AssertionError("Exact two-call / one-native / six-boundary accounting differs")
        if not gate.routes[0]["ledgers_equal"] or budget.receipt()["status"]!="closed":
            raise AssertionError("The live shared owner did not close consistently")
        from policy_math import clock
        result["terminal_eta"]=1.0*clock(2)[0]
        admission.verify_inputs(ctx)
        guard()
        result["complete"]=True
    except BaseException:
        result["failures"].append(traceback.format_exc())
    finally:
        signal.alarm(0)
        if budget is not None:
            result["final_owner"]=budget.receipt()
        if gate is not None:
            result["routes"]=gate.routes
            try:
                gate.close()
                result["original_forward_restored"]=True
            except BaseException:
                result["complete"]=False
                result["failures"].append(traceback.format_exc())
        for hook in hooks:
            hook.remove()
        if ctx is not None:
            try:
                after=ctx["Q"].module_hashes(ctx["model"])
                result["weights_unchanged"]=after==ctx["hashes"]
                result["rng_unchanged"]=rng is None or ctx["torch"].equal(rng,ctx["torch"].get_rng_state())
                write(output/"MODEL_BINDING.json",{"before":ctx["hashes"],"after":after,
                      "definition":ctx["definition"],"binding":ctx["binding"]})
                if not result["weights_unchanged"] or not result["rng_unchanged"]:
                    raise AssertionError("Weights or generation RNG changed")
            except BaseException:
                result["complete"]=False
                result["failures"].append(traceback.format_exc())
        if meter is not None:
            write(output/"EXECUTED_LEDGER.json",{"image_flow":meter.report(),"completed_calls":completed["calls"]})
            meter.close()
        if hia is not None:
            write(output/"HIA_CHOICES.json",{"binding":hia.binding,"native_entered":hia.entered,
                                           "native_completed":hia.completed,"records":hia.records})
        if cursor is not None and not result["complete"]:
            arrays["last_physical_state"]=cursor.state.detach().cpu().numpy().copy()
        if arrays:
            with (output/"OUTPUTS.npz").open("xb") as stream:
                ctx["np"].savez_compressed(stream,**arrays)
    result["actual_new_work"]={"entered_batch_nfe":0 if meter is None else meter.calls,
        "completed_batch_nfe":completed["calls"],"sample_nfe":0 if meter is None else 8*meter.calls,
        "linear_mac":0 if meter is None else meter.macs}
    result.update(wall_seconds=time.perf_counter()-tick,cpu_seconds=time.process_time()-cpu,
                  peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024)
    if result["wall_seconds"]>p["runtime"]["science_seconds"] or result["peak_rss_bytes"]>p["runtime"]["memory_max_bytes"]:
        result["complete"]=False
        result["failures"].append("Final source resource limit exceeded")
    write(output/"RESULT.json",result)
    print(json.dumps({"complete":result["complete"],"actual_new_work":result["actual_new_work"],
                      "failures":result["failures"]}),flush=True)
    return 0 if result["complete"] else 4


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("asset-root","prefix-root","finish-root","equal-sources","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    raise SystemExit(execute(parser.parse_args()))
