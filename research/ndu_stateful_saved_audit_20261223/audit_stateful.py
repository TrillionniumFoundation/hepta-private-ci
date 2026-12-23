"""One source-bound stdlib saved-only readback; no producer or ML imports."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import traceback

ROOT=Path(__file__).resolve().parent
MODULES=("audit_words","frozen_audit_codec","audit_parameters","audit_inputs","audit_originals",
         "audit_execution","audit_generation","audit_scores","audit_panel","audit_soft_structure",
         "audit_integration","audit_normalized_proxy")
PROXY_SHA="32bab652cf973379fba8b04e56249bd9392bae357f0518431f0bd1c0fcb88613"
CODEC_SHA="f6c0107008610a3a7bfd5292869ca421ee90c88770f0926dd031502fcf6feedb"


def need(ok,why):
    if not ok:
        raise ValueError(why)


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def strict(raw):
    def pairs(rows):
        out={}
        for k,v in rows:
            need(k not in out,"Duplicate bootstrap JSON field");out[k]=v
        return out
    def bad(_):
        raise ValueError("Nonfinite bootstrap JSON token")
    def number(s):
        x=float(s);need(math.isfinite(x),"Overflowing bootstrap JSON float");return x
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad,parse_float=number)


def stamp(s):
    return tuple(getattr(s,k) for k in
                 ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns"))


def original(path,cap):
    p=Path(path)
    need(p.is_absolute() and p==p.resolve() and not any(q.is_symlink() for q in (p,*p.parents)),
         "Absolute canonical original, no symlink")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap,
             "Bounded regular single-link original")
        raw=f.read(cap+1);after=os.fstat(f.fileno())
    need(len(raw)==before.st_size and stamp(before)==stamp(after)==stamp(p.lstat()),
         "Stable whole original")
    return raw,stamp(after)


def pin(raw,wanted):
    need(type(wanted) is dict and set(wanted)=={"bytes","sha256"}
         and type(wanted["bytes"]) is int and wanted["bytes"]>=0
         and re.fullmatch("[a-f0-9]{64}",wanted["sha256"]) is not None,
         "Exact external byte identity")
    need(identity(raw)==wanted,"Externally fixed original byte identity")


def load_sources(manifest_sha):
    need(re.fullmatch("[a-f0-9]{64}",manifest_sha) is not None,"Full external reader manifest SHA")
    raw,st=original(ROOT/"SOURCE_MANIFEST.json",262144)
    need(identity(raw)["sha256"]==manifest_sha,"Frozen independent reader source manifest")
    m=strict(raw)
    need(m["schema"]=="stateful-saved-audit-source-v1" and type(m["files"]) is dict
         and 1<=len(m["files"])<=32,"New reader closure")
    source={"SOURCE_MANIFEST.json":raw};observed={"SOURCE_MANIFEST.json":st}
    for name,row in m["files"].items():
        need(type(name) is str and re.fullmatch(r"[A-Za-z0-9_.-]+",name) is not None,
             "Flat source namespace")
        data,st=original(ROOT/name,262144)
        need(type(row) is dict and set(row)=={"bytes","sha256","git_blob_sha1"},"Full reader source identity")
        pin(data,{k:row[k] for k in ("bytes","sha256")})
        blob=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
        need(blob==row["git_blob_sha1"],"Exact source Git blob")
        source[name]=data;observed[name]=st
    need("audit_stateful.py" in source and "PROTOCOL.json" in source
         and {n+".py" for n in MODULES}<set(source),"Complete executable source closure")
    need(identity(source["audit_normalized_proxy.py"])["sha256"]==PROXY_SHA
         and identity(source["frozen_audit_codec.py"])["sha256"]==CODEC_SHA,
         "Unchanged independently reviewed dependencies")
    modules={}
    for name in MODULES:
        need(name not in sys.modules,"No preinstalled reader module")
        spec=importlib.util.spec_from_file_location(name,ROOT/(name+".py"))
        module=importlib.util.module_from_spec(spec)
        sys.modules[name]=module
        exec(compile(source[name+".py"],str(ROOT/(name+".py")),"exec"),module.__dict__)
        modules[name]=module
    return source,observed,modules


def descriptor(value,cap):
    need(type(value) is dict and set(value)=={"path","bytes","sha256"},"Original file descriptor")
    raw,st=original(value["path"],cap)
    pin(raw,{k:value[k] for k in ("bytes","sha256")})
    return raw,st


def run(request_raw,request_stamp,request_path,source,source_stats,modules):
    w=modules["audit_words"];io=modules["audit_originals"]
    request=strict(request_raw)
    need(set(request)=={"schema","reader_source_manifest_sha256","archive","configuration","build",
         "execution_source_manifest","native_collection","output"},"Exact eight-field audit request")
    need(request["schema"]=="stateful-saved-audit-request-v1"
         and request["reader_source_manifest_sha256"]==identity(source["SOURCE_MANIFEST.json"])["sha256"],
         "New audit mode and source identity")
    names={"archive":96<<20,"configuration":4<<20,"build":4<<20,
           "execution_source_manifest":4<<20,"native_collection":4<<20}
    paths=[Path(request[k]["path"]) for k in names]
    need(len(set(paths))==len(paths),"Distinct complete external originals")
    output=Path(request["output"])
    # This admission precedes every mkdir, copy, import of data or target decode.
    need(output.is_absolute() and not output.exists() and not output.is_symlink()
         and output.parent.resolve()==output.parent,"Fresh canonical private output")
    evidence=io.Evidence(output,[ROOT,Path(request_path),*paths])
    errors=[];summary={};external={};external_stats={};completed=False
    evidence.put("REQUEST.original.json",request_raw)
    for name,raw in source.items():
        evidence.put("sources/"+name,raw)
    evidence.json("SOURCE_BEFORE.json",{n:{"identity":identity(b),"stat":source_stats[n]}
                                      for n,b in source.items()})
    try:
        for name,cap in names.items():
            raw,st=descriptor(request[name],cap);external[name]=raw;external_stats[name]=st
            if name!="archive":
                evidence.put("external/"+name+".original.json",raw)
        evidence.json("INPUT_BEFORE.json",{n:{"descriptor":request[n],"stat":external_stats[n]}
                                          for n in names})
        archive=io.OriginalArchive(external["archive"],
                     {k:request["archive"][k] for k in ("bytes","sha256")})
        provenance={"configuration":external["configuration"],"build":external["build"],
                    "source_manifest":external["execution_source_manifest"]}
        bound=modules["audit_execution"].verify_execution(archive,provenance)
        native=modules["audit_execution"].link_native_collection(
            external["native_collection"],bound,provenance)
        evidence.json("EXECUTION_BINDING.json",bound)
        evidence.json("NATIVE_COLLECTION_LINK.json",native)
        evidence.json("ORIGINAL_MEMBERS.json",{"files":archive.index,"all_CRC_and_SHA_checked":True,
                                             "raw_bytes":archive.raw_bytes})
        inputs=modules["audit_inputs"].admit_inputs(
            archive.read("provenance/originals/input/stateful_train_inputs.private.zip"),
            archive.read("provenance/originals/input/head8.f32le"))
        evidence.json("INPUT_AUDIT.json",inputs.summary)
        science=archive.view("science")
        parameters=modules["audit_parameters"].verify_parameters(
            science,inputs.original_head8,inputs.original_layout)
        evidence.json("PARAMETER_AUDIT.json",parameters.summary)
        structure=modules["audit_soft_structure"].verify_soft_structure(science,inputs,parameters)
        evidence.json("SOFT_ARRAYS_AUDIT.json",structure)
        proxy=modules["audit_normalized_proxy"].audit_proxy(science,inputs.targets)
        evidence.json("NORMALIZED_PROXY_AUDIT.private.json",proxy)
        integration=modules["audit_integration"].audit_integration(archive,science,inputs,parameters)
        evidence.json("INTEGRATION_AUDIT.json",integration)
        before=modules["audit_panel"].audit_stage(science,"before",parameters.before,inputs)
        evidence.json("ACTUAL_BEFORE_AUDIT.private.json",before.result)
        after=modules["audit_panel"].audit_stage(science,"after",parameters.after,inputs)
        evidence.json("ACTUAL_AFTER_AUDIT.private.json",after.result)
        differences=modules["audit_panel"].compare_stages(before,after)
        policy=modules["audit_panel"].compare_policies(before,after)
        evidence.json("ACTUAL_DIFFERENCES.json",differences)
        evidence.json("POLICY_COUNTS_DIAGNOSTIC.private.json",policy)
        evidence.json("ORIGINAL_READ_ACCESS.json",archive.accesses)
        summary={"schema":"stateful-independent-saved-summary-v1","passed":True,
           "new_independent_schema":True,"complete_science_files":1585,"soft_files":201,
           "actual_files":1378,"integration_files":6,"binary_files":78,"binary_bytes":103043248,
           "parameter_blocks_before_after":22,"gradient_blocks_each":18,"gradient_coordinates_each":825228,
           "actual_trees":16,"actual_payload_occurrences":1216,"actual_terminals":1168,
           "actual_pairing_cells":640,"actual_leaf_target_pairs":9344,"policy_nodes_compared":72,
           "full_saved_arrays_finite_layout_hash_checked":True,
           "same_graph_gradient_word_comparison":True,"one_proposal_word_arithmetic_recomputed":True,
           "actual_raw_codec":differences,
           "normalized_proxy":{"delta_J":proxy["delta_J"],"delta_pooled":proxy["delta_pooled"],
               "metric_is_not_actual_codec_quality":True},
           "native_30_files_two_copies_recollected_by_this_reader":False,
           "model_forward_or_VJP_or_encoder_or_optimizer_reexecuted":False,
           "selected_contexts":list(range(8,16)),"evaluation_payload_reads":0,
           "negative_differences_preserved":True,"policy_tie_jump_not_conditional_learning_proof":True,
           "CE_f64_is_not_a_Q32_or_outward_certified_interval":True}
        completed=True
    except BaseException as exc:
        err={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        errors.append(err);traceback.print_exc()
        try:
            evidence.json("AUDIT_EXCEPTION.original.json",err)
        except BaseException:
            traceback.print_exc()
    # A failure is still followed by complete possible source/input observations.
    post={"sources":{},"external_inputs":{},"errors":[]}
    try:
        for name,raw in source.items():
            current,st=original(ROOT/name,262144)
            post["sources"][name]={"identity":identity(current),"stat":st}
            need(current==raw and st==source_stats[name],"Reader source bytes/stat changed")
        current,st=original(request_path,262144)
        need(current==request_raw and st==request_stamp,"Exact request changed")
        for name,raw in external.items():
            current,st=original(request[name]["path"],names[name])
            post["external_inputs"][name]={"identity":identity(current),"stat":st}
            need(current==raw and st==external_stats[name],"Original bytes/stat changed after readback")
    except BaseException as exc:
        err={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        post["errors"].append(err);errors.append(err);traceback.print_exc()
    try:
        evidence.json("IDENTITIES_AFTER.json",post)
        passed=completed and not errors
        if not passed:
            summary={**summary,"passed":False}
        evidence.finish(passed,summary,errors)
    except BaseException as exc:
        err={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
        traceback.print_exc();evidence.failed_finalization(err)
        return 1
    print(json.dumps({"passed":passed,"schema":"stateful-saved-audit-terminal-v1",
                      "output_files":len(evidence.files),"model_calls":0},sort_keys=True))
    return 0 if passed else 1


def main():
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--request");mode.add_argument("--output-gate")
    parser.add_argument("--request-sha256",required=True)
    parser.add_argument("--source-manifest-sha256",required=True)
    args=parser.parse_args();os.umask(0o077);sys.dont_write_bytecode=True
    need(sys.flags.optimize==0,"Ordinary Python; assertions are not disabled")
    source,stats,modules=load_sources(args.source_manifest_sha256)
    if args.output_gate:
        result=modules["audit_originals"].verify_completion(
            args.output_gate,source,stats,args.source_manifest_sha256,args.request_sha256)
        print(json.dumps(result,sort_keys=True));return 0
    request,st=original(args.request,262144)
    need(identity(request)["sha256"]==args.request_sha256,"External complete request SHA")
    return run(request,st,args.request,source,stats,modules)


if __name__=="__main__":
    raise SystemExit(main())
