"""Frozen finite rebind qualification. Preparation is not execution approval."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import stat
import struct
import sys
import time
import traceback

def need(ok, message):
    if not ok:
        raise RuntimeError(message)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def read_bound(path, maximum):
    path=Path(path)
    before=path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink()
         and before.st_size<=maximum,"bounded regular input")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as stream:
        held=os.fstat(stream.fileno())
        raw=stream.read(maximum+1)
        after=os.fstat(stream.fileno())
    named=path.lstat()
    def identity(s):
        return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
    need(identity(before)==identity(held)==identity(after)==identity(named),"input changed")
    need(len(raw)==before.st_size<=maximum,"complete bounded input")
    return raw

def write_json(path, value):
    raw=(json.dumps(value,ensure_ascii=True,sort_keys=True,indent=2)+"\n").encode()
    need(len(raw)<=1048576,"small output")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,"wb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return pin(raw)

def load_module(name,path,package=False):
    spec=importlib.util.spec_from_file_location(name,path,
        submodule_search_locations=[str(path.parent)] if package else None)
    need(spec is not None and spec.loader is not None,"module specification")
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module

def timeout_signal(signum, frame):
    raise TimeoutError("qualification work deadline")

def reject_external_actions(event,args):
    if event in {"subprocess.Popen","os.system","os.fork","os.forkpty",
                 "os.posix_spawn","socket.__new__","socket.connect","ctypes.dlopen"}:
        raise RuntimeError("qualification forbids external action: "+event)

class CallProfile:
    """Observe exact code identities, without replacing any candidate method."""
    def __init__(self, candidate, mib, keys):
        self.counts={k:0 for k in keys}
        targets={
            "history_constructor":candidate.ConsumedHistoryDeclarationV1.__init__,
            "history_validator":candidate.validate_history,
            "snapshot_constructor":candidate.DeclaredMIB1SnapshotV1.__init__,
            "snapshot_validator":candidate.validate_snapshot,
            "premises_constructor":candidate.UnverifiedExternalPremisesV1.__init__,
            "premises_validator":candidate.validate_premises,
            "proposal_constructor":candidate.SourceOnlyConditionalRebindProposalV1.__init__,
            "rebind_entry":candidate.propose_nested_rebind_source_only_v1,
            "mib1_loads":mib.MarkovParameterBoxState.loads.__func__,
            "mib1_constructor":mib.MarkovParameterBoxState.__init__,
            "mib1_post_init":mib.MarkovParameterBoxState.__post_init__,
            "mib1_dumps":mib.MarkovParameterBoxState.dumps,
            "mib1_initial":mib.MarkovParameterBoxState.initial.__func__,
            "mib1_step":mib.MarkovParameterBoxState.step,
            "ratio_bounds":mib.ratio_bounds,
            "decision":mib.MarkovParameterBoxState.decision,
            "choose_or_keep":mib.MarkovParameterBoxState.choose_or_keep,
            "rejection_constructor":candidate.RebindRejected.__init__}
        need(set(targets)==set(keys),"profile target closure")
        self.codes=tuple(fn.__code__ for fn in targets.values())
        self.names={id(fn.__code__):name for name,fn in targets.items()}
        need(len(self.names)==len(targets),"distinct code identities")
    def __call__(self,frame,event,arg):
        if event=="call":
            name=self.names.get(id(frame.f_code))
            if name is not None:
                self.counts[name]+=1
    def delta(self,before):
        return {k:v-before[k] for k,v in self.counts.items()}

def exact_generation(value):
    if type(value) is bool:
        return value
    need(type(value) is str and 1<=len(value)<=20,"generation transport")
    answer=int(value)
    need(str(answer)==value,"canonical generation")
    return answer

def prefix_bytes(spec,fixtures):
    if set(spec)=={"ascii"}:
        return spec["ascii"].encode("ascii")
    need(set(spec)=={"file"} and spec["file"] in fixtures,"fixed prefix file")
    return fixtures[spec["file"]]

def raw_state(spec):
    raw=struct.pack("<4sIIIIIII",b"MIB1",*spec["box"],spec["cursor"],*spec["interval"])
    kind=spec["raw_kind"]
    if kind=="bytearray":
        return bytearray(raw)
    if kind=="short31":
        return raw[:-1]
    if kind=="bad_magic":
        return b"BAD!"+raw[4:]
    need(kind=="bytes","fixed raw transport")
    return raw

def history_value(value):
    return {"stream_ref":value.stream_ref,"initial_instance_ref":value.initial_instance_ref,
        "observations_ascii":value.observations.decode("ascii"),
        "model_contract":value.model_contract,"initial_law":value.initial_law,
        "conditioning_basis":value.conditioning_basis}

def snapshot_value(value):
    return {"state_hex":value.state_bytes.hex(),"generation":str(value.generation),
            "history":history_value(value.history)}

def proposal_value(proposal):
    current=proposal.expected_current
    same=proposal.replacement.history is current.history
    return {"expected_current":snapshot_value(current),
        "replacement":{"state_hex":proposal.replacement.state_bytes.hex(),
            "generation":str(proposal.replacement.generation),
            "same_history_object_as_expected":same,
            "different_history":None if same else history_value(proposal.replacement.history)},
        "declared_premises":{name:getattr(proposal.declared_premises,name) for name in (
            "old_all_models_inclusion_ref","authentic_labels_and_sampling_ref",
            "independent_calibration_data_ref","simultaneous_new_box_coverage_ref",
            "inclusion_scope","calibration_role","independence_scope")},
        "checked_invariants":list(proposal.checked_invariants),
        "unchecked_obligations":list(proposal.unchecked_obligations),
        "status":proposal.status,
        "external_premises_authenticated":proposal.external_premises_authenticated,
        "parameter_coverage_verified":proposal.parameter_coverage_verified,
        "consumer_commit_performed":proposal.consumer_commit_performed,
        "numerical_qualification_inherited":proposal.numerical_qualification_inherited,
        "observation_or_label_consumed":proposal.observation_or_label_consumed}

def execute_value(row,document,fixtures,candidate,cache):
    phase="unentered"
    try:
        if row["kind"]=="chain":
            current=cache[row["current_from"]]["proposal"].replacement
            expected=cache[row["expected_from"]]["proposal"].replacement
            premises=cache[row["premises_from"]]["premises"]
        else:
            need(row["kind"]=="independent","fixed value kind")
            spec=row["current"]
            phase="construct_history"
            fields=dict(document["defaults"]["history"],**spec["history_fields"])
            history=candidate.ConsumedHistoryDeclarationV1(
                observations=prefix_bytes(spec["prefix"],fixtures),**fields)
            phase="construct_current"
            current=candidate.DeclaredMIB1SnapshotV1(
                raw_state(spec),history,exact_generation(spec["generation"]))
            override=row["expected_current"]
            if override=="same_object":
                expected=current
            else:
                need(type(override) is dict,"expected override")
                expected_spec=dict(spec,**override)
                expected_history=history
                if "prefix" in override or "history_fields" in override:
                    phase="construct_expected_history"
                    expected_fields=dict(fields,**override.get("history_fields",{}))
                    expected_history=candidate.ConsumedHistoryDeclarationV1(
                        observations=prefix_bytes(expected_spec["prefix"],fixtures),**expected_fields)
                phase="construct_expected"
                expected=candidate.DeclaredMIB1SnapshotV1(
                    raw_state(expected_spec),expected_history,
                    exact_generation(expected_spec["generation"]))
            phase="construct_premises"
            premise_spec=row["premises"]
            if premise_spec["kind"]=="typed":
                fields=dict(document["defaults"]["premises"],**premise_spec["overrides"])
                premises=candidate.UnverifiedExternalPremisesV1(**fields)
            else:
                need(premise_spec["kind"]=="dict","premises transport")
                premises=dict(premise_spec["value"])
        box=row["new_box"]["items"]
        if row["new_box"]["kind"]=="tuple":
            box=tuple(box)
        else:
            need(row["new_box"]["kind"]=="list","box transport")
            box=list(box)
        phase="entry"
        proposal=candidate.propose_nested_rebind_source_only_v1(
            current,expected,box,premises)
        cache[row["id"]]={"current":current,"premises":premises,"proposal":proposal}
        return {"id":row["id"],"kind":"value","ok":True,"phase":phase,
                "result":proposal_value(proposal),"error":None}
    except Exception as exc:
        return {"id":row["id"],"kind":"value","ok":False,"phase":phase,
                "result":None,"error":{"type":type(exc).__name__,
                  "code":getattr(exc,"code",None),"message":str(exc)}}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--plan",required=True)
    parser.add_argument("--plan-sha256",required=True)
    args=parser.parse_args()
    start=time.monotonic()
    plan_raw=read_bound(args.plan,65536)
    need(pin(plan_raw)["sha256"]==args.plan_sha256,"plan SHA")
    plan=json.loads(plan_raw)
    root=Path(args.plan).resolve().parent
    need(Path(__file__).resolve()==root/"qualify_nested_rebind_v1.py","qualifier location")
    need(plan["schema"]=="a053.mib1-rebind.qualification-plan.v1","plan schema")
    output=Path(plan["child_output"])
    need(output==root/"first_run_v1"/"child" and not os.path.lexists(output),"fresh child namespace")
    limits=plan["limits"]
    need(limits["child_work_seconds"]==42 and limits["child_wall_seconds"]==45
         and limits["child_as_bytes"]==536870912 and limits["child_cpu_seconds"]==[30,35]
         and limits["file_bytes"]==1048576,"frozen limits")
    output.mkdir(mode=0o700)
    work_deadline=start+42
    normal_deadline=start+45
    signal.signal(signal.SIGALRM,timeout_signal)
    signal.setitimer(signal.ITIMER_REAL,max(0.001,work_deadline-time.monotonic()))
    phase,failure="input_seal",None
    before,after,output_pins,original_records={},{},{},[]
    profile,reference_summary=None,None
    counts={"value_records":0,"accepted_proposals":0,"expected_rejections":0,
        "constructor_rejections":0,"entry_rejections":0,"semantic_noncoverage_records":0,
        "continuation_records":0,"candidate_records":0,"candidate_imports":0,
        "reference_imports":0,"reference_records":0}
    resources={"as":list(resource.getrlimit(resource.RLIMIT_AS)),
        "cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
        "fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
        "affinity":sorted(os.sched_getaffinity(0))}
    try:
        need(resources["as"]==[536870912]*2 and resources["cpu"]==[30,35]
             and resources["fsize"]==[1048576]*2 and len(resources["affinity"])==1,"actual child limits")
        for name,expected in plan["inputs"].items():
            need(pin(read_bound(root/name,expected["bytes"]))==expected,"before input "+name)
            before[name]=expected
        input_raw=read_bound(root/"QUALIFICATION_INPUTS_V1.json",262144)
        document=json.loads(input_raw)
        need(document["expected"]==plan["expected"]
             and document["record_ids"]==plan["case_ids"],"frozen input manifest")
        fixtures={}
        for name,expected in document["fixtures"].items():
            raw=read_bound(root/name,expected["bytes"])
            need(pin(raw)==expected,"prefix fixture")
            fixtures[name]=raw
        write_json(output/"INPUT_SEAL.json",{"attempt":plan["attempt"],"plan_pin":pin(plan_raw),
            "input_pins_before":before,"inputs_pin":pin(input_raw),
            "candidate_imports":0,"reference_imports":0,"author_constructed_only":True})
        sys.addaudithook(reject_external_actions)
        phase="candidate_import"
        package="a053_frozen_mib1_rebind_v1"
        load_module(package,root/"candidate/mib1_rebind_v1/__init__.py",package=True)
        counts["candidate_imports"]+=1
        candidate=load_module(package+".rebind",root/"candidate/mib1_rebind_v1/rebind.py")
        mib=sys.modules[package+".fixed_mib1"]
        need(candidate.MAX_HISTORY_BYTES==65536 and candidate.MAX_GENERATION==(1<<64)-1
             and mib.Q==65536 and mib.M==1073741824,"unchanged candidate constants")
        profile=CallProfile(candidate,mib,document["expected"]["candidate_profile"])
        sys.setprofile(profile)
        cache={}
        destination=output/"CANDIDATE_RECORDS.original.jsonl"
        fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        written=0
        with os.fdopen(fd,"wb") as stream:
            def retain(record):
                nonlocal written
                raw=(json.dumps(record,ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n").encode()
                written+=len(raw)
                need(written<=262144,"candidate aggregate byte cap")
                stream.write(raw);stream.flush();os.fsync(stream.fileno())
                original_records.append(record)
                counts["candidate_records"]+=1
            phase="candidate_value_records"
            for row in document["cases"]:
                need(time.monotonic()<work_deadline,"value pre-call deadline")
                previous=dict(profile.counts)
                record=execute_value(row,document,fixtures,candidate,cache)
                record["calls"]=profile.delta(previous)
                retain(record)
                counts["value_records"]+=1
                need(record["ok"] is row["expect"]["ok"]
                     and record["phase"]==row["expect"]["phase"],"unexpected outcome "+row["id"])
                need(record["calls"]==document["call_vectors"][row["call_vector"]],
                     "actual call graph "+row["id"])
                if record["ok"]:
                    counts["accepted_proposals"]+=1
                    counts["semantic_noncoverage_records"]+=int(row.get("semantic_witness") is True)
                else:
                    need(record["error"]["type"]=="RebindRejected"
                         and record["error"]["code"]==row["expect"]["code"],"unexpected rejection "+row["id"])
                    counts["expected_rejections"]+=1
                    counts["entry_rejections" if record["phase"]=="entry" else "constructor_rejections"]+=1
            phase="candidate_continuations"
            for track in document["continuations"]:
                previous=dict(profile.counts)
                source=cache[track["from"]]
                old=mib.MarkovParameterBoxState.loads(source["current"].state_bytes)
                new=mib.MarkovParameterBoxState.loads(source["proposal"].replacement.state_bytes)
                for j,symbol in enumerate(track["suffix"],1):
                    need(time.monotonic()<work_deadline,"step pre-call deadline")
                    if j>1:
                        previous=dict(profile.counts)
                    observation=1 if symbol=="+" else -1
                    old=old.step(observation)
                    new=new.step(observation)
                    old_raw,new_raw=old.dumps(),new.dumps()
                    decision=new.decision()
                    actions=[{"baseline":b,"action":new.choose_or_keep(b)} for b in (-1,1)]
                    record={"id":track["id"]+"_%02d"%j,"kind":"continuation","ok":True,
                        "phase":"continuation","from":track["from"],"step_index":j,
                        "observation":observation,"old_state_hex":old_raw.hex(),
                        "new_state_hex":new_raw.hex(),"decision":decision,"actions":actions,
                        "calls":profile.delta(previous)}
                    retain(record)
                    counts["continuation_records"]+=1
                    vector="continuation_first" if j==1 else "continuation"
                    need(record["calls"]==document["call_vectors"][vector],"step exact call graph")
        need([r["id"] for r in original_records]==plan["case_ids"],"complete ordered records")
        need(profile.counts==plan["expected"]["candidate_profile"],"total candidate profile")
        output_pins["CANDIDATE_RECORDS.original.jsonl"]=pin(read_bound(destination,262144))
        phase="candidate_sealed"
        sealed_calls=dict(profile.counts)
        output_pins["CANDIDATE_SEAL.json"]=write_json(output/"CANDIDATE_SEAL.json",
            {"attempt":plan["attempt"],"counts":dict(counts),"profile":sealed_calls,
             "records_pin":output_pins["CANDIDATE_RECORDS.original.jsonl"],
             "reference_imports":0,"reference_calls":0,"elapsed_seconds":time.monotonic()-start})
        sealed=read_bound(destination,262144)
        need(pin(sealed)==output_pins["CANDIDATE_RECORDS.original.jsonl"],"unchanged candidate seal")
        restored=[json.loads(line) for line in sealed.splitlines()]
        need(restored==original_records,"sealed records readback")
        phase="independent_reference"
        counts["reference_imports"]+=1
        ref_module=load_module("a053_rebind_reference_v1",root/"independent_rebind_reference_v1.py")
        reference=ref_module.Reference(document,fixtures)
        reference_path=output/"REFERENCE_RECORDS.original.jsonl"
        fd=os.open(reference_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        written=0
        with os.fdopen(fd,"wb") as stream:
            for original in restored:
                need(time.monotonic()<work_deadline,"reference deadline")
                counts["reference_records"]+=1
                record=reference.check_record(original)
                raw=(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode()
                written+=len(raw)
                need(written<=1048576,"reference aggregate cap")
                stream.write(raw);stream.flush();os.fsync(stream.fileno())
                need(record["passed"] is True,"independent reference "+original["id"])
        output_pins["REFERENCE_RECORDS.original.jsonl"]=pin(read_bound(reference_path,1048576))
        reference_summary=reference.finish()
        output_pins["REFERENCE_SUMMARY.json"]=write_json(output/"REFERENCE_SUMMARY.json",reference_summary)
        need(reference_summary["counts_match"] and reference_summary["passed"],"reference summary")
        need(profile.counts==sealed_calls,"no candidate call by reference")
        need(counts==plan["expected_runtime_counts"],"complete actual counts")
        phase="post_input_guards"
        for name,expected in plan["inputs"].items():
            need(pin(read_bound(root/name,expected["bytes"]))==expected,"after input "+name)
            after[name]=expected
        need(before==after and read_bound(args.plan,65536)==plan_raw,"unchanged inputs and plan")
        need(time.monotonic()<work_deadline,"post-guard work deadline")
    except BaseException as exc:
        failure={"phase":phase,"type":type(exc).__name__,"message":str(exc),
                 "traceback":traceback.format_exc(limit=12)}
    finally:
        sys.setprofile(None)
        signal.setitimer(signal.ITIMER_REAL,0)
    recovery_errors=[]
    for name in ("INPUT_SEAL.json","CANDIDATE_RECORDS.original.jsonl","CANDIDATE_SEAL.json",
                 "REFERENCE_RECORDS.original.jsonl","REFERENCE_SUMMARY.json"):
        try:
            output_pins[name]=pin(read_bound(output/name,1048576))
        except FileNotFoundError:
            output_pins.setdefault(name,{"missing":True})
        except BaseException as exc:
            recovery_errors.append({"name":name,"type":type(exc).__name__,"message":str(exc)})
    success=failure is None and not recovery_errors and time.monotonic()<normal_deadline
    result={"schema":"a053.mib1-rebind.qualification-result.v1","attempt":plan["attempt"],
        "success_before_final_store":success,"failure":failure,"phase":phase,
        "counts":counts,"candidate_profile":None if profile is None else profile.counts,
        "resources":resources,"input_pins_before":before,"input_pins_after":after,
        "original_output_pins":output_pins,"recovery_errors":recovery_errors,
        "reference_summary":reference_summary,"elapsed_seconds":time.monotonic()-start,
        "author_constructed_only":True,"actual_labeled_samples":None,
        "external_premises_authenticated":False,"parameter_coverage_verified":False,
        "consumer_commit_performed":False,"ordinary_consumer_calls":0,
        "old_panel_reruns":0,"long_history_filter_updates":0,"H_calls":0,
        "model_calls":0,"retry":0}
    result_pin=write_json(output/"RESULT.json",result)
    final={"attempt":plan["attempt"],"result_pin":result_pin,
        "success":success and time.monotonic()<normal_deadline,
        "after_result_seconds":time.monotonic()-start}
    write_json(output/"FINAL_EVENT.json",final)
    post_store_ok=time.monotonic()<normal_deadline
    print(json.dumps({"attempt":plan["attempt"],"success":final["success"] and post_store_ok,
        "result_pin":result_pin,"candidate_records":counts["candidate_records"],
        "reference_records":counts["reference_records"]},separators=(",",":")),flush=True)
    return 0 if final["success"] and post_store_ok else 1

if __name__=="__main__":
    raise SystemExit(main())

