"""Freeze a new normal private CPU600 request; never plan or execute it."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import time
import zipfile

PARENTS=("configured_parent","latest_retained")
SAFE_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
CORE_PINS={
 "canonical_wire.py":(11055,"43fc87df4e3252a18de582a96751dd09fc5f9484ad9c16f2e9d8eb25b9d61212"),
 "contexts.py":(6129,"6f8dca899ce896f247f25210af1ddb4c96495f53ad6ef7bd5a25d41f472a1a1e"),
 "data_axis.py":(8541,"7776e2c5a682b338e29efe1d2d28e345392cc09843766c4a8093253d2d6034d7"),
 "exact_reference.py":(4870,"6e5bd12e6042d54a661d0dcf115ba7babe8052e767aa88947f823ddc53071092"),
 "limits_work.py":(4354,"ccea18574e132f1418f68b55249a4d2167af45d43a8e0b42c8f122259824e9b1"),
 "parameter_axis.py":(11334,"02fb1ed3cb145ecd80386fe5b93d5739a667f17fccb4073a8046e513e56dd6b6"),
 "records.py":(2396,"bb3dd92e416c5d4ecf6635b550a7110effc831eb98aaa4b535801f3e0751b753"),
 "protected_reduction.py":(6658,"fcea638c255abfbe087866d3e9fc84de861f40322110743070005aa9d51a8459"),
 "source_gram.py":(8822,"7157f2052604fa3fbe2a4be6941b3e59d5b55c23e20563769c8d2393ba3a5ef3"),
 "dyadic_gram.py":(10411,"c0b6e712efb824ba2efabee391d24992192ceae4ed2f27e3f2657fdf35da0a13")}
NEW_MODULES=("stream_composition.py","cache_codec.py","q224_runner.py","qualify_small.py")
ARTIFACT_NAMES=["configured_parent.data_cache.bin","latest_retained.data_cache.bin",
 "configured_parent.stats.jsonl","latest_retained.stats.jsonl","RESULT.json","ARTIFACTS.json"]


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def need(ok,message):
    if not ok:
        raise ValueError(message)


def write_new(path,raw,private=False):
    with path.open("xb") as stream:
        stream.write(raw)
    os.chmod(path,0o600 if private else 0o644)
    return identity(raw)


def bootstrap(sources,ids,protocol_sha,request_id):
    header=("import hashlib,json,os,sys,tempfile,time,traceback\nfrom pathlib import Path\n"
        "STARTED_WALL=time.monotonic()\n"
        "MODULES="+repr(sources)+"\n"
        "IDENTITIES="+repr(ids)+"\n"
        "PROTOCOL_SHA="+repr(protocol_sha)+"\n"
        "REQUEST_ID="+repr(request_id)+"\n"
        "ARTIFACT_NAMES="+repr(ARTIFACT_NAMES)+"\n")
    body=r'''
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
out=Path.cwd()
try:
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[name]="1"
    module_root=Path(tempfile.mkdtemp(prefix="q224_modules_",dir=str(out)))
    for name,source in MODULES.items():
        raw=source.encode("utf-8")
        if {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}!=IDENTITIES[name]:
            raise ValueError("Embedded source identity differs")
        (module_root/name).write_bytes(raw)
    sys.path.insert(0,str(module_root))
    private_root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
    if not private_root.is_absolute() or not private_root.is_dir():
        raise ValueError("Normal private input root unavailable")
    boot_raw=Path(__file__).read_bytes()
    import q224_runner
    result=q224_runner.run(private_root,out,PROTOCOL_SHA,REQUEST_ID,IDENTITIES,STARTED_WALL,
        {"bytes":len(boot_raw),"sha256":hashlib.sha256(boot_raw).hexdigest()})
    print(json.dumps({"status":result["status"],"completed_parents":result["completed_parents"],
                      "completed_source_records":result["completed_source_records"]}))
    code=0 if result["status"]=="COMPLETED_Q224_DATA_COMPOSITION_PRIOR_PENDING" else 1
except BaseException as error:
    result={"schema":"pft.q224-bootstrap-failure.v1","status":"BOOTSTRAP_FAILED",
            "error_type":type(error).__name__,"error":str(error),"traceback":traceback.format_exc(),
            "new_model_forwards":0,"physical_prior_applied":False,
            "full_physical_L2_solved":False,"request_id":REQUEST_ID,
            "process_cpu_seconds":time.process_time(),"wall_seconds":time.monotonic()-STARTED_WALL}
    for name in ARTIFACT_NAMES:
        if name not in ("RESULT.json","ARTIFACTS.json") and not (out/name).exists():
            (out/name).write_bytes(b"" if name.endswith(".jsonl") else
                                  canonical({"status":"NOT_CREATED","valid_data_cache":False}))
    (out/"RESULT.json").write_bytes(canonical(result))
    files={}
    for name in ARTIFACT_NAMES:
        if name!="ARTIFACTS.json":
            raw=(out/name).read_bytes()
            files[name]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    (out/"ARTIFACTS.json").write_bytes(canonical({"status":"BOOTSTRAP_FAILED","files":files}))
    print(json.dumps({"status":"BOOTSTRAP_FAILED","error_type":type(error).__name__}))
    code=1
sys.exit(code)
'''
    return (header+body).encode("utf-8")


def main(args):
    started_wall,started_cpu=time.monotonic(),time.process_time()
    need(SAFE_ID.fullmatch(args.request_id) is not None,"Existing runtime request ID grammar")
    remote=Path(args.remote_input_directory)
    need(remote.is_absolute() and ".." not in remote.parts,"Absolute nontraversing remote input directory")
    root,task,durable=args.source_root.resolve(strict=True),args.task_root.resolve(strict=True),args.durable_root.resolve(strict=True)
    prepared=args.prepared.resolve(strict=True)
    prep_raw=(prepared/"PREPARATION.private.json").read_bytes()
    prep=json.loads(prep_raw)
    need(prep["status"]=="COMPLETED_FIXED_Q224_PREPARATION"
         and prep["all_existing_basis_identities_matched"] is True
         and prep["new_model_loads"]==prep["new_model_forwards"]==prep["training_steps"]==0,
         "Completed original-basis preparation required")
    need(identity((root/"prepare_sources_recovery.py").read_bytes())["sha256"]==prep["source_sha256"],
         "Preparation source differs")
    source_paths={name:task/"decentral_bridge/references/typed"/name for name in CORE_PINS}
    source_paths["protected_reduction.py"]=task/"decentral_bridge/block_l2_v1/protected_reduction.py"
    source_paths["source_gram.py"]=task/"decentral_bridge/source_gram_v2/source_gram.py"
    source_paths["dyadic_gram.py"]=durable/"dyadic_gram_v3/dyadic_gram.py"
    source_paths.update({name:root/name for name in NEW_MODULES})
    sources={}
    ids={}
    for name,path in sorted(source_paths.items()):
        raw=path.read_bytes()
        if name in CORE_PINS:
            need((len(raw),hashlib.sha256(raw).hexdigest())==CORE_PINS[name],"Original module identity differs: "+name)
        compile(raw.decode("utf-8"),name,"exec")
        sources[name]=raw.decode("utf-8"); ids[name]=identity(raw)
    qraw=(root/"QUALIFICATION_RESULT.json").read_bytes(); qualified=json.loads(qraw)
    need(qualified["status"]=="COMPLETED" and qualified["check_count"]==26
         and all(x["passed"] is True for x in qualified["checks"])
         and qualified["actual_840_records_executed"] is False,"Small exact qualification incomplete")
    qmanifest_raw=(root/"QUALIFICATION_SOURCE_MANIFEST.private.json").read_bytes()
    qmanifest=json.loads(qmanifest_raw)
    for name in ("stream_composition.py","cache_codec.py","qualify_small.py"):
        entries=[x for x in qmanifest["files"] if Path(x["path"]).name==name]
        need(len(entries)==1 and {k:entries[0][k] for k in ("bytes","sha256")}==ids[name],
             "Small qualification used different module: "+name)
    sys.path[:0]=[str(root),str(task/"decentral_bridge/references/typed"),
        str(task/"decentral_bridge/source_gram_v2"),str(task/"decentral_bridge/block_l2_v1"),
        str(durable/"dyadic_gram_v3")]
    from stream_composition import (make_contract,DEFAULT_BATCH,EXPECTED_LIMITS,PROFILE,
                                    rational_sources,transport_guard)
    from q224_runner import read_projected
    from protected_reduction import digest_object
    implementation={"runtime_source_files":ids,"composition_profile":PROFILE,
        "source_rounding":"fixed stored F64 projection then exact dyadic statistics",
        "physical_prior_applied":False,"full_physical_L2_solved":False}
    protocol={"schema":"pft.q224-data-only-batch.v3","request_id":args.request_id,
        "runtime_profile":"private-ml-cpu600-as16g-art96m-v1",
        "composition_profile":PROFILE,"parents_order":list(PARENTS),
        "expected_records_per_parent":840,"expected_records_total":1680,
        "physical_prior_applied":False,"full_physical_L2_solved":False,
        "physical_prior_status":"PENDING_INDEPENDENT_SOURCE_VERIFICATION",
        "reference_metric_treated_as_identity":False,
        "runtime_source_files":ids,"implementation":implementation,
        "typed_limits":EXPECTED_LIMITS,"batch_limits":DEFAULT_BATCH,
        "preparation_identity":identity(prep_raw),"small_qualification_identity":identity(qraw),
        "small_qualification_source_manifest_identity":identity(qmanifest_raw),
        "projected_inputs":{},"parent_sources":{},"contracts":{},"contract_sha256":{},
        "canonical_wire_saved_in_full":False,"output_files":ARTIFACT_NAMES,
        "target_scope":"soft equality data statistics for frozen max-competitor-plus-.01 target; not strict margin acceptance",
        "physical_workers":0,"new_model_forwards":0,
        "cost_scope":"all context/source make+decode verification, bounded pair merges, transport, ledger and exact cache; no model replay"}
    transport={}
    for parent in PARENTS:
        expected=prep["parents"][parent]
        spec={k:expected["projected_input"][k] for k in ("bytes","sha256")}
        name=parent+".full_projected.private.npz"
        a,r,w,metadata=read_projected(prepared,name,spec,expected)
        contract=make_contract(a,r,w,metadata,implementation,DEFAULT_BATCH)
        need(contract["record_count"]==840 and len(contract["pair_order"])==105,
             "Frozen actual full-coordinate roster differs")
        trace={}; guard=transport_guard(*rational_sources(a,r,w),trace)
        transport[parent]={"bound":guard,"work":trace}
        protocol["projected_inputs"][name]=spec
        protocol["parent_sources"][parent]={key:expected[key] for key in
            ("source_metadata_sha256","source_identity","source_array_identities","projection_array_ids")}
        protocol["contracts"][parent]=contract
        protocol["contract_sha256"][parent]=digest_object(contract)
    raw_protocol=canonical(protocol)
    need(len(raw_protocol)<=131072,"Protocol admission size")
    source=bootstrap(sources,ids,identity(raw_protocol)["sha256"],args.request_id)
    compile(source.decode("utf-8"),"cloud_source.py","exec")
    need(len(source)<=2*1024*1024,"Normal source 2-MiB contract")
    args.output.mkdir(parents=True,exist_ok=False); os.chmod(args.output,0o700)
    inputs=args.output/"private_inputs"; inputs.mkdir(mode=0o700)
    for name,spec in protocol["projected_inputs"].items():
        raw=(prepared/name).read_bytes(); need(identity(raw)==spec,"Input changed during freeze")
        write_new(inputs/name,raw,private=True)
    write_new(inputs/"batch_protocol.private.json",raw_protocol,private=True)
    manifest={"schema":"hepta-private-input-manifest-v1","owning_task":args.request_id,
        "is_private":True,"license_name":"User-authorized-private-derived_Apache-2.0-base",
        "total_bytes":0,"files":[]}
    for p in sorted(inputs.iterdir()):
        spec=identity(p.read_bytes())
        need(0<spec["bytes"]<=4*1024*1024,"Per-input4MiB gate")
        manifest["files"].append({"name":p.name,"path":str(remote/p.name),**spec})
        manifest["total_bytes"]+=spec["bytes"]
    need(len(manifest["files"])==3 and manifest["total_bytes"]<=8*1024*1024,"Input count/total gate")
    mraw=canonical(manifest)
    need(len(mraw)<=131072,"Manifest byte gate")
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_STORED) as archive:
        archive.writestr("manifest.json",mraw)
        for p in sorted(inputs.iterdir()):
            archive.writestr(p.name,p.read_bytes())
    need(len(buffer.getvalue())<=9*1024*1024,"Stored input ZIP gate")
    source_id=write_new(args.output/"cloud_source.py",source)
    manifest_id=write_new(args.output/"private-input-manifest.json",mraw,private=True)
    write_new(args.output/"SOURCE_MODULES.json",canonical(ids))
    summary={"schema":"pft.q224-data-freeze.v1","status":"FROZEN_NOT_DISPATCHED",
        "request_id":args.request_id,"source":source_id,"protocol":identity(raw_protocol),
        "manifest":manifest_id,"private_input_count":3,"private_total_bytes":manifest["total_bytes"],
        "zip_stored_size_bound":len(buffer.getvalue()),"preparation":identity(prep_raw),
        "projection_input_generation":"same numeric-v2/new-basis identities",
        "transport_admission":transport,"expected_records_total":1680,"physical_prior_applied":False,
        "model_forwards":0,"full_840_records_executed":False,
        "freeze_cost":{"wall_seconds":time.monotonic()-started_wall,"cpu_seconds":time.process_time()-started_cpu}}
    write_new(args.output/"FREEZE_SUMMARY.private.json",canonical(summary),private=True)
    print(json.dumps({key:summary[key] for key in
        ("status","request_id","source","protocol","manifest","private_input_count","private_total_bytes","freeze_cost")}))
    return summary


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("prepared","source-root","task-root","durable-root","output"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--request-id",required=True)
    parser.add_argument("--remote-input-directory",required=True)
    main(parser.parse_args())

