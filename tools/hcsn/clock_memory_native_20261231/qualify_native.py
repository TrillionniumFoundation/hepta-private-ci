"""One frozen finite clock-memory native qualification; no CPU ingest replay."""
import argparse
import json
import os
from pathlib import Path
import platform
import struct
import sys
import tempfile
import time
from . import adapter, raw
from ..clock_memory_20261231.model import restore_gene

MANIFEST_SHA = "60a0f135de5ad109f8b58f4c6c3d01fc63a7f696d1daf4d41efb0d131314baee"
ADMISSION_NAMES = ("s2-c1-step00","s33-c8-step35","reject-entry-weight-two")
PYTHON = "3.14.4"
MACHINE = "x86_64"


def read(path):
    return json.loads(Path(path).read_bytes())


def files_under(root):
    result = {}
    for path in sorted(Path(root).rglob("*")):
        if path.is_symlink():
            raise ValueError("symlink in frozen files")
        if path.is_file():
            result[str(path.relative_to(root))] = adapter.identity(path.read_bytes())
    return result


def verify_files(root, manifest, *, exact=False, excluded=()):
    root = Path(root)
    for name, expected in manifest.items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("unsafe member")
        path = root/relative
        if path.is_symlink() or adapter.identity(path.read_bytes()) != expected:
            raise ValueError("frozen member differs: "+name)
    if exact and set(files_under(root))-set(excluded) != set(manifest):
        raise ValueError("frozen file set differs")


def copy_file(source, target):
    adapter.write_bytes(target, Path(source).read_bytes())


def inputs(root):
    data = (root/"MANIFEST.json").read_bytes()
    if adapter.identity(data)["sha256"] != MANIFEST_SHA:
        raise ValueError("original input manifest differs")
    verify_files(root,read(root/"FILES.json"),exact=True,excluded=("FILES.json",))
    manifest = json.loads(data)
    if (manifest["prepared_calls"],manifest["positive_calls"],manifest["rejected_calls"]) != (153,91,62):
        raise ValueError("input budget differs")
    calls = manifest["calls"]
    if len(calls)!=153 or [r["number"] for r in calls]!=list(range(1,154)):
        raise ValueError("input order differs")
    for row in calls:
        if type(row["status"]) is not int or row["status"] not in (0,10,13):
            raise ValueError("invalid frozen status")
        for role,item in row["files"].items():
            if role not in ("config","input","before","expected"):
                raise ValueError("unknown frozen input role")
            if adapter.identity((root/item["path"]).read_bytes()) != {k:item[k] for k in ("bytes","sha256")}:
                raise ValueError("frozen call bytes differ")
        if set(row["files"]) != {"config","input","before","expected"}:
            raise ValueError("incomplete frozen call")
    return manifest


def prepare(original, compiled, output):
    original,compiled = Path(original).resolve(strict=True),Path(compiled).resolve(strict=True)
    manifest = inputs(original)
    result = read(compiled/"RESULT.json")
    if (result["source"]["sha256"] != adapter.SOURCE_SHA or result["image"] != adapter.IMAGE
            or result["installation"] != adapter.INSTALLATION
            or result["original_manifest_sha256"] != MANIFEST_SHA
            or type(result["native_calls"]) is not int or result["native_calls"] != 0
            or result["python"] != PYTHON or result["machine"] != MACHINE
            or any(x in ("hia_evaluate","hia_adopt") for x in result["methods"])):
        raise ValueError("compile preflight differs")
    if adapter.identity((compiled/"clock_memory.so").read_bytes()) != adapter.IMAGE:
        raise ValueError("actual preflight image differs")
    output = Path(output).resolve()
    output.mkdir(parents=True,exist_ok=False)
    source_root = Path(__file__).parents[3]
    source_files = files_under(source_root)
    for name in source_files:
        copy_file(source_root/name,output/"source"/name)
    for name in files_under(original):
        copy_file(original/name,output/"inputs"/name)
    for name in files_under(compiled):
        copy_file(compiled/name,output/"compile_preflight"/name)
    by_name = {row["name"]:row for row in manifest["calls"]}
    admission = [by_name[name] for name in ADMISSION_NAMES]
    adapter.save(output/"ADMISSION.json",admission)
    runtime_binding = dict(schema="hepta.clock-memory-native-runtime.v1",
        source_manifest=source_files,hepta_pin=adapter.PIN,source_sha256=adapter.SOURCE_SHA,
        image=adapter.IMAGE,installation=adapter.INSTALLATION,python=PYTHON,host_machine=MACHINE,
        abi="MCV1/MIV1/MSV1",slots=[2,33],channels=[1,8],
        values="exact i32 words",clock="u63 continuous grid, arbitrary first tick",
        normal_rejection="status 10/13 preserves the entire state buffer")
    runtime_id = adapter.identity(adapter.canonical(runtime_binding))["sha256"]
    protocol = dict(schema="hepta.clock-memory-native-qualification.v1",
        status="frozen-before-numerical-execution",runtime_binding=runtime_binding,runtime_identity=runtime_id,
        original_input_manifest_sha256=MANIFEST_SHA,
        original_cases=dict(total=153,positive=91,rejected=62,groups=manifest["groups"]),
        compile_preflight=adapter.identity((compiled/"RESULT.json").read_bytes()),
        admission=admission,
        budgets=dict(owned_positive=91,owned_rejection=62,total_owned=153,
            build_admission_baseline=3,build_admission_candidate=3,actual_native_budget=159,
            warmup=0,repetitions=1,max_build_attempts=1,max_run_attempts=1,max_attempts_per_key=1,
            new_cpu_model_ingests=0,new_reference_transitions=0,new_natural_task_samples=0),
        stop_rule="first mismatch, trap, incomplete receipt, I/O failure or uncertain outcome stops; no automatic replay",
        positive_state_consumption="within each fixed group use the previous actual returned state as next before; require equality to frozen input",
        equality="all config/input/state bytes and exact integer return status",
        execution=dict(home_relative=".cache/cm56618",output_relative="r",temporary_relative="r/tmp",
            per_call_fsync=True,full_service_journal=True,shared_environment_changed=False),
        limits=["finite ABI qualification, not all slots/channels exhaustively enumerated",
            "new slot only; no production model or Cell adopted","event identities are opaque references",
            "complete external frontier is host responsibility; tags/count/cursor alone are not history authority",
            "no native interpolation, resize, persistence or external task result",
            "no foundation-model quality or continuous-memory sufficiency claim"],
        prior_qualifications_inherited=False)
    adapter.save(output/"PROTOCOL.json",protocol)
    adapter.save(output/"FROZEN.json",files_under(output))
    print(json.dumps(dict(status="frozen-no-numerical-execution",
        protocol_sha256=adapter.identity((output/"PROTOCOL.json").read_bytes())["sha256"],
        runtime_identity=runtime_id,members=len(read(output/"FROZEN.json")),native_calls=0)),flush=True)


def verify_call(directory,sequence,protocol_sha,acquired):
    intent_path,receipt_path,done_path = [directory/name for name in ("INTENT.json","RECEIPT.json","DONE.json")]
    if (directory/"EXCEPTION.json").exists():
        raise ValueError("call has a retained exception")
    intent,receipt,done = map(read,(intent_path,receipt_path,done_path))
    key = "clock-memory-native01/"+str(sequence)
    for record in (intent,done):
        if (type(record.get("sequence")) is not int or record["sequence"]!=sequence
                or record.get("request_key")!=key or record.get("protocol_sha256")!=protocol_sha):
            raise ValueError("call identity differs")
    if (done["intent"]!=adapter.identity(intent_path.read_bytes())
            or done["receipt"]!=adapter.identity(receipt_path.read_bytes())
            or intent["image"]!=adapter.IMAGE):
        raise ValueError("completion does not bind intent and receipt")
    values = [(directory/(name+".bin")).read_bytes() for name in ("config","query","before")]
    for name,data in zip(("config","query","before"),values):
        if intent[name]!=adapter.identity(data):
            raise ValueError("saved input binding differs")
    returned = [(directory/("returned_"+str(i)+".bin")).read_bytes() for i in range(3)]
    adapter.validate_lease_receipt(receipt,acquired)
    code,after = adapter.validate_receipt(receipt,returned,*values)
    if type(done["status"]) is not int or done["status"]!=code or done["after"]!=adapter.identity(after):
        raise ValueError("saved completion differs")
    return code,after


def positive_binding(root,row,config,query,before,after=None):
    metadata = row["metadata"]
    group = metadata["group"]
    gene_bytes = (root/(group+".gene.json")).read_bytes()
    gene = restore_gene(gene_bytes,expected_identity=adapter.identity(gene_bytes)["sha256"])
    if raw.config_bytes(gene)!=config:
        raise ValueError("native config differs from full authored Gene")
    previous = raw.decode_state(gene,before)
    if previous.identity != metadata["before_identity"]:
        raise ValueError("complete before frontier differs")
    channels=gene.channels
    values=struct.unpack_from("<"+"i"*channels,query,128)
    event=query[128+4*channels:].hex()
    if raw.input_bytes(previous,metadata["clock_tick"],values,event,expected_state=previous.identity)!=query:
        raise ValueError("input differs from admitted full state and Gene")
    if after is None:return group,previous
    current=raw.decode_state(gene,after)
    if current.identity!=metadata["after_identity"] or len(current.rows)!=metadata["valid_count"]:
        raise ValueError("returned canonical state differs")
    return group,current


def run(prepared,hepta,output,expected_protocol):
    prepared=Path(prepared).resolve(strict=True)
    protocol_raw=(prepared/"PROTOCOL.json").read_bytes()
    protocol_sha=adapter.identity(protocol_raw)["sha256"]
    if protocol_sha!=expected_protocol:
        raise ValueError("external frozen protocol digest differs")
    protocol=read(prepared/"PROTOCOL.json")
    verify_files(prepared,read(prepared/"FROZEN.json"),exact=True,excluded=("FROZEN.json",))
    runtime=adapter.identity(adapter.canonical(protocol["runtime_binding"]))["sha256"]
    if protocol["runtime_identity"]!=runtime:
        raise ValueError("runtime binding differs")
    source_root=Path(__file__).parents[3]
    verify_files(source_root,protocol["runtime_binding"]["source_manifest"],exact=True)
    if platform.python_version()!=PYTHON or platform.machine()!=MACHINE:
        raise ValueError("frozen Python or machine differs")
    root=prepared/"inputs";manifest=inputs(root)
    output=Path(output).resolve()
    if output!=(Path.home()/".cache/cm56618/r").resolve():
        raise ValueError("short task-owned persistent output required")
    output.mkdir(parents=True,exist_ok=False);adapter.syncdir(output.parent)
    tmp=output/"tmp";tmp.mkdir();os.environ["TMPDIR"]=str(tmp);tempfile.tempdir=str(tmp)
    adapter.save(output/"RUN_INTENT.json",dict(protocol_sha256=protocol_sha,runtime_identity=runtime,
        planned_native_calls=159,max_attempts=1,started_unix_ns=time.time_ns()))
    started=time.monotonic_ns();native=None;admission=None;compared=0
    groups={};counts=dict(positive=0,rejected=0,actual_state_edges=0)
    try:
        cases=[]
        for row in read(prepared/"ADMISSION.json"):
            values=[(root/row["files"][name]["path"]).read_bytes() for name in ("config","input","before")]
            cases.append(dict(function=adapter.FUNCTION,arguments=[dict(bytes_hex=x.hex()) for x in values],
                expected=dict(status="returned",values=[row["status"]])))
        native=adapter.NativeClockMemory(hepta,output/"native",
            (source_root/"tools/hcsn/clock_memory_native_20261231/clock_memory.hepta").read_bytes(),cases,protocol_sha)
        admission=adapter.admission_summary(output/"native")
        for row in manifest["calls"]:
            sequence=row["number"]
            config,query,before,expected=[(root/row["files"][name]["path"]).read_bytes()
                for name in ("config","input","before","expected")]
            group=None
            causal_edge=False
            if row["status"]==0:
                group,_=positive_binding(root,row,config,query,before)
                if group in groups:
                    if groups[group]["after"]!=before:
                        raise ValueError("next frozen state does not consume previous actual returned bytes")
                    before=groups[group]["after"]
                    causal_edge=True
            code,after,receipt=native.invoke(config,query,before,"clock-memory-native01/"+str(sequence))
            directory=output/"native/calls"/format(sequence,"04d")
            retained_code,retained_after=verify_call(directory,sequence,protocol_sha,native.acquired)
            if code!=row["status"] or retained_code!=code or after!=expected or retained_after!=after:
                raise AssertionError("native full-buffer or status mismatch")
            semantic=None
            if code==0:
                group,state=positive_binding(root,row,config,query,before,after)
                groups[group]=dict(after=after,identity=state.identity,cursor=state.cursor,count=len(state.rows))
                semantic=dict(group=group,canonical_identity=state.identity,cursor=state.cursor,count=len(state.rows),
                    consumes_previous_actual=row["metadata"]["ordinal"]>0)
                counts["positive"]+=1
                counts["actual_state_edges"]+=int(causal_edge)
            else:
                if after!=before:raise AssertionError("normal reject changed state")
                counts["rejected"]+=1
            adapter.save(directory/"COMPARISON.json",dict(sequence=sequence,name=row["name"],status="passed",
                actual_status=code,protocol_sha256=protocol_sha,expected=adapter.identity(expected),
                actual=adapter.identity(after),semantic=semantic))
            compared+=1
            if compared%32==0 or compared==153:
                adapter.save(output/"checkpoints"/(format(compared,"04d")+".json"),
                    dict(compared_calls=compared,counts=counts,admission_native_calls=6,
                        last_completion=adapter.identity((directory/"DONE.json").read_bytes()),
                        protocol_sha256=protocol_sha))
                print(json.dumps(dict(compared_calls=compared,admission_native_calls=6)),flush=True)
        native.close();native=None;adapter.pin(Path(hepta).resolve(strict=True))
        if counts!=dict(positive=91,rejected=62,actual_state_edges=86) or compared!=153:
            raise AssertionError("finite count mismatch")
        inputs(root);verify_files(source_root,protocol["runtime_binding"]["source_manifest"],exact=True)
        answer=dict(status="passed",protocol_sha256=protocol_sha,runtime_identity=runtime,
            image=adapter.IMAGE,source_sha256=adapter.SOURCE_SHA,installation=adapter.INSTALLATION,
            owned_native_calls=153,admission_native_calls=admission["measured_calls"],actual_total_native_calls=159,
            counts=counts,groups={name:{k:v for k,v in value.items() if k!="after"} for name,value in groups.items()},
            elapsed_ns=time.monotonic_ns()-started,admission=admission,
            new_cpu_model_ingests=0,new_reference_transitions=0,new_natural_task_samples=0,new_gpu_calls=0,
            scope="finite authored memory ABI, exact complete buffers; no production adoption or memory sufficiency claim",
            timing_scope="one finite qualification including process, artifact and durable I/O; not a comparative benchmark")
        adapter.save(output/"RESULT.json",answer)
        print(json.dumps(dict(status="passed",actual_total_native_calls=159,counts=counts)),flush=True)
    except BaseException as error:
        if native is not None:
            try:native.close()
            except BaseException as cleanup:error.add_note("close also failed: "+repr(cleanup))
        try:
            call_root=output/"native/calls"
            intents=list(call_root.glob("*/INTENT.json"));receipts=list(call_root.glob("*/RECEIPT.json"));done=list(call_root.glob("*/DONE.json"))
            adapter.save(output/"FAILURE.json",dict(type=type(error).__name__,error=str(error),
                protocol_sha256=protocol_sha,compared_calls=compared,compared_counts=counts,admission=admission,
                presence_only=dict(intents=len(intents),receipts=len(receipts),completions=len(done)),
                accounting="file presence is not verified completion; incomplete/unknown executions are not replayed"))
        except BaseException as secondary:error.add_note("failure save also failed: "+repr(secondary))
        raise


def main():
    parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("prepare");p.add_argument("--original",type=Path,required=True);p.add_argument("--compiled",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    r=sub.add_parser("run");r.add_argument("--prepared",type=Path,required=True);r.add_argument("--hepta",type=Path,required=True);r.add_argument("--output",type=Path,required=True);r.add_argument("--expected-protocol",required=True)
    args=parser.parse_args()
    if args.command=="prepare":prepare(args.original,args.compiled,args.output)
    else:run(args.prepared,args.hepta,args.output,args.expected_protocol)


if __name__=="__main__":
    main()
