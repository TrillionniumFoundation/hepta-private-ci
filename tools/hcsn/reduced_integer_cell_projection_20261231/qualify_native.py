"""Qualify a frozen reduced typed query with durable native-call evidence."""
import argparse
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch
from . import binding

ROOT=Path(__file__).resolve().parents[3]
PIN="4959d90065628ef211531e7272e74d4f980d11b3"
sha=binding.digest
FIELDS=("head_id","head_archive","model_id","bank_archive","bank_config",
    "bank_budget","bank_runtime","state_payload_sha256","projection_output_sha256",
    "cursor","table","remaining_horizon","selected_row","action","kind","child_rows",
    "value_at_projected_belief_fraction","projected_mass_units","projected_mass_deficit",
    "projection_l1_error_fraction","projection_l1_bound_fraction",
    "optimal_value_interval_at_exact_belief","selected_policy_regret_bound_fraction",
    "action_stable_at_exact_belief")
MIN_FREE_BYTES=32*1024*1024

def syncdir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def mkdir(path):
    path.mkdir(parents=True,exist_ok=True)
    syncdir(path);syncdir(path.parent)

def save(path,value):
    """Publish complete serialized bytes atomically without replacing a prior file."""
    raw=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    mkdir(path.parent)
    fd,temporary=tempfile.mkstemp(prefix="."+path.name+".pending-",dir=path.parent)
    primary=None
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.link(temporary,path)
        syncdir(path.parent)
    except BaseException as error:
        primary=error
        raise
    finally:
        try:
            os.unlink(temporary)
            syncdir(path.parent)
        except BaseException as cleanup:
            if primary is None:raise
            primary.add_note("atomic publication cleanup also failed: "+repr(cleanup))
    return sha(raw)

def read(path):return json.loads(path.read_text())
def identity(raw):return dict(bytes=len(raw),sha256=sha(raw))

def check_pin(hepta):
    head=subprocess.check_output(["git","-C",str(hepta),"rev-parse","HEAD"],text=True).strip()
    if head!=PIN:raise ValueError("Hepta source pin differs")
    dirty=subprocess.check_output(["git","-C",str(hepta),"status","--porcelain","--untracked-files=no"],text=True)
    if dirty:raise ValueError("Hepta tracked source changed")

def source_files():
    files={Path(__file__),Path(binding.__file__),Path(binding.reduce.__file__),Path(binding.full.__file__)}
    files.update(Path(m.__file__) for m in binding.full.dependencies())
    files.update((Path(binding.projection_raw.__file__).with_name("exact_project_q30.hepta"),
        Path(binding.legacy.integer_raw.__file__).with_name("exact_bank_step.hepta"),
        Path(binding.legacy.alpha_raw.__file__).with_name("ndu_alpha_q30.hepta")))
    return {str(p.relative_to(ROOT)):sha(p.read_bytes()) for p in sorted(files)}

def input_files(retained):
    return {p.name:sha(p.read_bytes()) for p in sorted(retained.iterdir()) if p.is_file()
        and (p.name in ("PROTOCOL.json","DECISIONS.json","COLD_RESULT.json","RUNTIME.json") or p.suffix==".npz")}

def schedule(retained):
    entries=read(retained/"DECISIONS.json")
    if len(entries)!=17 or len({x["name"] for x in entries})!=17:
        raise ValueError("expected seventeen retained main queries")
    cold=dict(name="cold-retained-query",state="dense64/32",
        decision=read(retained/"COLD_RESULT.json")["decision"])
    return entries,cold

def prepare(retained,output):
    output.mkdir(parents=True,exist_ok=False);syncdir(output.parent)
    inputs=input_files(retained);entries,cold=schedule(retained);pins=source_files()
    protocol=dict(schema="hepta.reduced-typed-native-qualification.v1",
        frozen_utc=datetime.now(timezone.utc).isoformat(),sources=pins,
        retained_inputs=inputs,hepta_head=PIN,source_bank_runtime=binding.full.QUALIFIED_BANK_RUNTIME,
        main_queries=[dict(name=x["name"],state=x["state"],old_decision_sha256=sha(binding.canonical(x["decision"]))) for x in entries],
        cold_query=dict(name=cold["name"],state=cold["state"],old_decision_sha256=sha(binding.canonical(cold["decision"]))),
        planned_owned=dict(projection=18,alpha=18,recurrence=0,total=36),
        planned_admission=dict(constructors=4,cases_per_constructor=3,
            baseline_calls_per_constructor=3,candidate_calls_per_constructor=3,total=24),
        planned_native_total=60,new_natural_samples=0,gradient_steps=0,
        parameter_edits=0,production_adoption=False,external_actions=False,
        runtime="new reduced query runtime; old exact bank/config/state identity retained",
        scoring="same stored complete F32 objective and original policy indices",
        reference="retained actual full-query decisions; no new full reference evaluations",
        durability="fsynced intent before invoke; atomic non-overwriting completion; partial evidence is unknown",
        minimum_free_bytes=MIN_FREE_BYTES,
        unknown_execution="never replay a started cohort or a started cold phase")
    for relative in pins:
        target=output/"source"/relative;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/relative,target)
    target=output/"inputs";target.mkdir()
    for name in inputs:shutil.copyfile(retained/name,target/name)
    save(output/"PROTOCOL.json",protocol)
    print(json.dumps(dict(status="prepared",protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        sources=len(pins),inputs=len(inputs),native_calls=0)),flush=True)

def validate_freeze(output):
    protocol=read(output/"PROTOCOL.json")
    if source_files()!=protocol["sources"]:raise ValueError("frozen source differs")
    if input_files(output/"inputs")!=protocol["retained_inputs"]:raise ValueError("frozen input differs")
    if shutil.disk_usage(output).free<protocol["minimum_free_bytes"]:
        raise RuntimeError("insufficient durable execution storage")
    return protocol

class LoggedNative:
    def __init__(self,native,output,role,phase):
        self.native,self.output,self.role,self.phase=native,output,role,phase
        self.receipt=native.receipt
        self.sequence=0
    def call(self,readonly,before):
        self.sequence+=1
        key="reduced-typed/"+self.phase+"/"+self.role+"/"+str(self.sequence)
        stem=self.output/"calls"/(self.phase+"-"+self.role+"-"+format(self.sequence,"04d"))
        intent=dict(schema="hepta.reduced-query-native-intent.v1",request_key=key,
            phase=self.phase,role=self.role,sequence=self.sequence,
            readonly=identity(readonly),readonly_hex=readonly.hex(),
            before=identity(before),before_hex=before.hex())
        ih=save(stem.with_suffix(".intent.json"),intent)
        if self.role=="projection":
            code,after,receipt=self.native.project(readonly,before,key)
        else:code,after,receipt=self.native.query(readonly,before,key)
        raw_call=self.native.calls[-1]
        if raw_call["request_key"]!=key:raise RuntimeError("native receipt request changed")
        for item in receipt["buffers"]:
            data=self.native.service.store.get(item["artifact"])[0]
            if sha(data)!=item["sha256"] or len(data)!=item["byte_length"]:
                raise RuntimeError("actual native artifact identity differs")
        save(stem.with_suffix(".done.json"),dict(schema="hepta.reduced-query-native-completion.v1",
            intent_sha256=ih,request_key=key,phase=self.phase,role=self.role,
            sequence=self.sequence,status=code,after=identity(after),after_hex=after.hex(),
            receipt=receipt,raw_call=raw_call))
        return code,after,receipt
    def project(self,payload):
        k,limbs,cursor,_=binding.projection_raw.parse_input(payload)
        return self.call(payload,binding.projection_raw.pack_output(k,limbs,cursor))
    def query(self,config,before):return self.call(config,before)

def completed_calls(output,phase):
    rows=[]
    sequences={"projection":[],"alpha":[]}
    for path in sorted((output/"calls").glob(phase+"-*.intent.json")):
        intent=read(path)
        done=path.with_name(path.name.replace(".intent.json",".done.json"))
        if not done.is_file():raise RuntimeError("unknown native outcome: missing completion")
        result=read(done)
        if result["intent_sha256"]!=sha(path.read_bytes()):raise RuntimeError("completion intent differs")
        if type(result["sequence"]) is not int:raise RuntimeError("completion sequence is not an integer")
        for field in ("request_key","phase","role","sequence"):
            if result[field]!=intent[field]:raise RuntimeError("completion binding differs")
        if intent["phase"]!=phase or intent["role"] not in ("projection","alpha"):
            raise RuntimeError("unexpected call phase or role")
        role,sequence=intent["role"],intent["sequence"]
        if type(sequence) is not int or sequence<1:
            raise RuntimeError("invalid call sequence")
        expected=phase+"-"+role+"-"+format(sequence,"04d")+".intent.json"
        if path.name!=expected or intent["request_key"]!="reduced-typed/"+phase+"/"+role+"/"+str(sequence):
            raise RuntimeError("call filename or request key differs")
        sequences[role].append(sequence)
        for name in ("readonly","before"):
            if identity(bytes.fromhex(intent[name+"_hex"]))!=intent[name]:
                raise RuntimeError("intent bytes differ")
        after=bytes.fromhex(result["after_hex"])
        if result["after"]!=identity(after):raise RuntimeError("completion output differs")
        receipt=result["receipt"];raw=result["raw_call"]
        image=binding.full.PROJECTION_IMAGE if role=="projection" else binding.full.ALPHA_IMAGE
        if receipt["artifact"]["sha256"]!=image["sha256"]:
            raise RuntimeError("owned receipt executed a different native image")
        if receipt["status"]!="returned" or receipt["termination_confirmed"] is not True:
            raise RuntimeError("completion lacks actual native termination")
        if (type(result["status"]) is not int or type(receipt["values"]) is not list
            or len(receipt["values"])!=1 or type(receipt["values"][0]) is not int
            or receipt["values"]!=[result["status"]]):
            raise RuntimeError("native result code differs")
        if raw["native_receipt"]!=receipt or raw["request_key"]!=intent["request_key"]:
            raise RuntimeError("raw receipt differs")
        if type(raw["status"]) is not int or raw["status"]!=result["status"]:
            raise RuntimeError("raw status differs")
        if raw["after"]!=result["after"] or raw["before"]!=intent["before"]:
            raise RuntimeError("raw output binding differs")
        if raw["input" if intent["role"]=="projection" else "config"]!=intent["readonly"]:
            raise RuntimeError("raw input binding differs")
        if len(receipt["buffers"])!=2:raise RuntimeError("native buffer mapping differs")
        for item,expected,argument,kind in zip(receipt["buffers"],(intent["readonly"],result["after"]),(0,1),("readbuf","mutbuf")):
            if (type(item["argument"]) is not int or item["argument"]!=argument
                or item["kind"]!=kind
                or type(item["byte_length"]) is not int or item["sha256"]!=expected["sha256"]
                or item["byte_length"]!=expected["bytes"]):
                raise RuntimeError("native artifact binding differs")
        rows.append(dict(request_key=intent["request_key"],role=intent["role"],
            status=result["status"],intent_sha256=result["intent_sha256"],
            completion_sha256=sha(done.read_bytes())))
    if len(list((output/"calls").glob(phase+"-*.done.json")))!=len(rows):
        raise RuntimeError("orphan completion exists")
    if any(sorted(seq)!=list(range(1,len(seq)+1)) for seq in sequences.values()):
        raise RuntimeError("duplicate or noncontiguous native sequence")
    return rows

def admission_summary(work):
    measurement=read(work/"measurements.json");result=[]
    for role in ("baseline","candidate"):
        run=measurement["native_runs"][role]["normal"];report=run["report"]
        if not (run["started"] and run["termination_confirmed"] and run["returncode"]==0
            and report["complete"] and report["completed_cases"]==3
            and report["planned_cases"]==3 and report["warmup"]==0 and report["repetitions"]==1
            and report["measured_calls"]==3):
            raise RuntimeError("native admission evidence incomplete")
        result.append(dict(role=role,calls=report["measured_calls"],
            completed_cases=report["completed_cases"],wall_ns=run["wall_ns"],
            native_ns=report["total_native_ns"]))
    return dict(measurements_sha256=sha((work/"measurements.json").read_bytes()),
        build_receipt_sha256=sha((work/"build_receipt.json").read_bytes()),
        measured_calls=sum(x["calls"] for x in result),runs=result)

def construct(stack,hepta,output,role,phase):
    save(output/("BUILD_"+phase+"_"+role+".intent.json"),dict(role=role,phase=phase,
        hepta_head=PIN,planned_admission_calls=6))
    work=output/"services"/(phase+"_"+role);mkdir(work.parent)
    native_class=binding.projection_raw.NativeProjection if role=="projection" else binding.legacy.alpha_raw.NativeAlpha
    native=stack.enter_context(native_class(hepta,work))
    summary=admission_summary(work)
    save(output/("BUILD_"+phase+"_"+role+".done.json"),summary)
    return LoggedNative(native,output,role,phase)

def compare_decision(entry,decision):
    old=entry["decision"]
    for field in FIELDS:
        if decision[field]!=old[field]:raise AssertionError((entry["name"],field))
    keep=decision["scored_original_rows"]
    if decision["row_error_radius_fractions"]!=[old["row_error_radius_fractions"][i] for i in keep]:
        raise AssertionError("retained coefficient error radii differ")
    if decision["original_alpha_config_sha256"]!=old["alpha_config_sha256"]:
        raise AssertionError("complete original score configuration differs")

def one_query(output,entry,projection,alpha,cache):
    inputs=output/"inputs";protocol=read(inputs/"PROTOCOL.json")
    profile=entry["state"].split("/")[0];spec=protocol["profiles"][profile]
    bank=binding.BoundExactBank((inputs/spec["weights_file"]).read_bytes(),
        binding.full.QUALIFIED_BANK_RUNTIME,spec["limbs"],spec["max_steps"])
    weights_id=entry["decision"]["head_archive"]
    key=(profile,weights_id)
    if key not in cache:
        weights=next(p.read_bytes() for p in inputs.glob("*.head.npz") if sha(p.read_bytes())==weights_id)
        runtime,record=binding.runtime_identity(projection,alpha,bank)
        cache[key]=binding.BoundReducedNDUHead(weights,bank,runtime)
    head=cache[key]
    state=replace(bank.initial(),payload=bytes.fromhex(protocol["fixed_states"][entry["state"]]["payload_hex"]))
    before=bank.checkpoint(state)
    with patch.object(binding.legacy,"project",side_effect=AssertionError("host projection forbidden")), \
         patch.object(binding.projection_raw,"reference",side_effect=AssertionError("projection oracle forbidden")), \
         patch.object(binding.legacy.alpha_raw,"reference",side_effect=AssertionError("score oracle forbidden")):
        decision,receipts=head.query(projection,alpha,state,entry["decision"]["requested_horizon"])
    if bank.checkpoint(state)!=before:raise AssertionError("query changed exact state")
    compare_decision(entry,decision)
    return dict(name=entry["name"],state=entry["state"],decision=decision,receipts=receipts)

class RetainingExitStack(ExitStack):
    def __init__(self,output,phase):
        super().__init__();self.output=output;self.phase=phase
    def __exit__(self,kind,value,traceback):
        if value is None:return super().__exit__(kind,value,traceback)
        try:super().__exit__(kind,value,traceback)
        except BaseException as cleanup:
            try:save(self.output/("CLEANUP_FAILURE_"+self.phase+".json"),
                dict(type=type(cleanup).__name__,error=str(cleanup),
                     primary_type=type(value).__name__,primary_error=str(value)))
            except BaseException:pass
        return False

def phase(hepta,output,name):
    validate_freeze(output);check_pin(hepta)
    entries,cold=schedule(output/"inputs")
    selected=entries if name=="main" else [cold]
    save(output/(name.upper()+"_INTENT.json"),dict(phase=name,
        protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),queries=len(selected)))
    decisions=[];cache={}
    with RetainingExitStack(output,name) as stack:
        projection=construct(stack,hepta,output,"projection",name)
        alpha=construct(stack,hepta,output,"alpha",name)
        for entry in selected:
            result=one_query(output,entry,projection,alpha,cache)
            save(output/"decisions"/(name+"-"+entry["name"]+".json"),result)
            decisions.append(result)
            print(json.dumps(dict(phase=name,completed_queries=len(decisions),
                name=entry["name"],kind=result["decision"]["kind"])),flush=True)
        bank=next(iter(cache.values())).bank
        runtime,record=binding.runtime_identity(projection,alpha,bank)
        save(output/("RUNTIME_"+name+".json"),dict(id=runtime,record=record))
    closures={}
    for role in ("projection","alpha"):
        closure=read(output/"services"/(name+"_"+role)/"closed.json")
        if not (closure["closed"] and not closure["active"] and not closure["blocked"]):
            raise RuntimeError("native lease did not close")
        closures[role]=closure
    calls=completed_calls(output,name)
    counts={role:sum(x["role"]==role for x in calls) for role in ("projection","alpha")}
    if counts!={"projection":len(selected),"alpha":len(selected)}:
        raise RuntimeError("actual call evidence count differs")
    admission={role:admission_summary(output/"services"/(name+"_"+role)) for role in ("projection","alpha")}
    result=dict(status="passed",phase=name,queries=len(decisions),counts=counts,
        owned_calls=len(calls),admission_calls=sum(x["measured_calls"] for x in admission.values()),
        admission=admission,calls=calls,closures=closures,runtime_id=runtime)
    save(output/(name.upper()+"_RESULT.json"),result)
    return result,decisions

def execute(hepta,output,cold=False):
    validate_freeze(output);check_pin(hepta)
    if cold:
        if not (output/"RUN_INTENT.json").is_file() or not (output/"MAIN_RESULT.json").is_file():
            raise RuntimeError("cold phase requires retained completed main phase")
        phase(hepta,output,"cold")
        return
    save(output/"RUN_INTENT.json",dict(schema="hepta.reduced-query-run-intent.v1",
        hepta=str(hepta.resolve()),output=str(output.resolve()),
        protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        started_utc=datetime.now(timezone.utc).isoformat(),
        no_replay_after_start=True))
    main,decisions=phase(hepta,output,"main")
    child=subprocess.run([sys.executable,"-B","-m",__package__+".qualify_native",
        "execute","--cold","--hepta",str(hepta),"--output",str(output)],
        cwd=ROOT,text=True,capture_output=True,timeout=240)
    save(output/"COLD_PROCESS.json",dict(returncode=child.returncode,
        stdout=child.stdout,stderr=child.stderr))
    if child.returncode!=0:raise RuntimeError("cold native process failed; retained original logs")
    cold_result=read(output/"COLD_RESULT.json")
    cold_decision=read(output/"decisions"/"cold-cold-retained-query.json")
    ordinary=next(x for x in decisions if x["name"]=="dense-cursor-32")
    if cold_decision["decision"]!=ordinary["decision"]:
        raise AssertionError("cold reduced decision differs from main decision")
    if read(output/"RUNTIME_main.json")!=read(output/"RUNTIME_cold.json"):
        raise AssertionError("cold reduced query runtime differs")
    calls=completed_calls(output,"main")+completed_calls(output,"cold")
    if len(calls)!=36:raise AssertionError("expected 36 complete owned native calls")
    native_total=main["owned_calls"]+cold_result["owned_calls"]+main["admission_calls"]+cold_result["admission_calls"]
    if native_total!=60:raise AssertionError("expected 60 actual native calls including build admission")
    validate_freeze(output);check_pin(hepta)
    result=dict(schema="hepta.reduced-typed-native-result.v1",status="passed",
        protocol_sha256=sha((output/"PROTOCOL.json").read_bytes()),
        completed_utc=datetime.now(timezone.utc).isoformat(),main_queries=17,cold_queries=1,
        actual_owned_calls=36,actual_projection_calls=18,actual_alpha_calls=18,
        actual_recurrence_calls=0,actual_build_admission_calls=24,actual_total_native_calls=native_total,
        retained_decision_comparisons=18,new_natural_samples=0,parameter_edits=0,
        gradient_steps=0,production_model_adopted=False,external_actions=False,
        full_state_unchanged=True,host_projection_oracle_used=False,
        independent_full_reference_rerun=False,runtime_id=main["runtime_id"],
        scope="typed complete-head reduced query, exact prior-state identity and original policy rows")
    save(output/"RESULT.json",result)
    save(output/"FROZEN.json",{str(p.relative_to(output)):identity(p.read_bytes())
        for p in sorted(output.rglob("*")) if p.is_file()})
    print(json.dumps(result),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("prepare","execute"))
    parser.add_argument("--retained",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--hepta",type=Path)
    parser.add_argument("--cold",action="store_true")
    args=parser.parse_args()
    try:
        if args.mode=="prepare":
            if args.retained is None:parser.error("--retained required")
            prepare(args.retained,args.output)
        else:
            if args.hepta is None:parser.error("--hepta required")
            execute(args.hepta,args.output,args.cold)
    except BaseException as error:
        if args.output.is_dir():
            try:save(args.output/("COLD_FAILURE.json" if args.cold else "FAILURE.json"),
                dict(type=type(error).__name__,error=str(error)))
            except BaseException:pass
        raise
