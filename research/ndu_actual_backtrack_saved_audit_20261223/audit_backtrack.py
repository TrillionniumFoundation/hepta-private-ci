"""One bounded source-pinned saved-only audit and a separate complete byte gate."""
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
MODULES=("audit_words","frozen_audit_codec","audit_parameters","audit_generation","audit_scores","audit_originals",
         "backtrack_audit_inputs","backtrack_audit_math","backtrack_audit_execution")
ROLES={"archive":96<<20,"configuration":1<<20,"build":1<<20,"execution_source_manifest":1<<20,"native_collection":1<<20}
FIXED=("REQUEST.original.json","SOURCE_BEFORE.json","INPUT_BEFORE.json","EXECUTION_BINDING.json",
 "ORIGINAL_MEMBERS.json","INPUT_AUDIT.json","BASELINE_AGGREGATE.json","SELECTION_AUDIT.json",
 "INTEGRATION_AUDIT.json","SUMMARY.json","ORIGINAL_READ_ACCESS.json","IDENTITIES_AFTER.json",
 "RESULT.json","OUTPUT_MANIFEST.json","TERMINAL.json")
LABELS=("step_1_32","step_1_128","step_1_512")


def need(ok,why):
    if not ok:raise ValueError(why)


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def strict(raw):
    def pairs(rows):
        out={}
        for k,v in rows:
            need(k not in out,"Duplicate bootstrap JSON field");out[k]=v
        return out
    def bad(_):raise ValueError("Nonfinite bootstrap JSON token")
    def number(s):
        v=float(s);need(math.isfinite(v),"Overflowing JSON number");return v
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad,parse_float=number)


def stamp(s):
    return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns"))


def original(path,cap):
    p=Path(path)
    need(p.is_absolute() and p==p.resolve() and not any(q.is_symlink() for q in (p,*p.parents)),
         "Canonical original path, no symlinks")
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"Bounded single-link regular original")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    need(len(raw)==a.st_size and stamp(a)==stamp(b)==stamp(p.lstat()),"Complete stable original")
    return raw,stamp(b)


def pin(raw,wanted):
    need(type(wanted) is dict and set(wanted)=={"bytes","sha256"} and type(wanted["bytes"]) is int
         and wanted["bytes"]>=0 and type(wanted["sha256"]) is str
         and re.fullmatch("[a-f0-9]{64}",wanted["sha256"]) is not None,"Exact byte identity")
    need(identity(raw)==wanted,"Externally pinned complete original")


def load_sources(manifest_sha):
    raw,st=original(ROOT/"SOURCE_MANIFEST.json",262144)
    need(identity(raw)["sha256"]==manifest_sha,"Externally frozen new-reader closure")
    m=strict(raw)
    need(m["schema"]=="backtrack-saved-audit-source-v1" and type(m["files"]) is dict
         and len(m["files"])==13,"Exact new reader source set")
    sources={"SOURCE_MANIFEST.json":raw};stats={"SOURCE_MANIFEST.json":st}
    for name,d in m["files"].items():
        need(type(name) is str and re.fullmatch(r"[A-Za-z0-9_.-]+",name),"Flat source namespace")
        b,st=original(ROOT/name,262144)
        need(type(d) is dict and set(d)=={"bytes","sha256","git_blob_sha1"},"Complete source descriptor")
        pin(b,{k:d[k] for k in ("bytes","sha256")})
        blob=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
        need(blob==d["git_blob_sha1"],"Full source Git blob")
        sources[name]=b;stats[name]=st
    expected={n+".py" for n in MODULES}|{"audit_backtrack.py","PROTOCOL.json","SOURCE_BINDINGS.json","README_ZH.md"}
    need(set(m["files"])==expected,"No omitted or extra executable/document dependency")
    bindings=strict(sources["SOURCE_BINDINGS.json"])
    for name,d in bindings["unchanged_helpers"].items():pin(sources[name],d)
    modules={}
    for name in MODULES:
        need(name not in sys.modules,"No preinstalled auditor module alias")
        spec=importlib.util.spec_from_file_location(name,ROOT/(name+".py"))
        mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod
        exec(compile(sources[name+".py"],str(ROOT/(name+".py")),"exec"),mod.__dict__)
        modules[name]=mod
    return sources,stats,modules,bindings


def descriptor(value,cap):
    need(type(value) is dict and set(value)=={"path","bytes","sha256"},"Exact external file descriptor")
    b,st=original(value["path"],cap);pin(b,{k:value[k] for k in ("bytes","sha256")})
    return b,st


def exception(exc):
    trace=traceback.TracebackException.from_exception(exc,capture_locals=False,
                         max_group_width=sys.maxsize,max_group_depth=sys.maxsize)
    return {"type":type(exc).__name__,"message":str(exc),"traceback":"".join(trace.format())}


def successful_names(sources):
    names=set(FIXED)|{"sources/"+n for n in sources}
    names|={"external/"+n+".original.json" for n in ROLES if n!="archive"}
    names|={"candidates/"+label+"/"+name for label in LABELS
            for name in ("PARAMETER_AUDIT.json","ACTUAL_AUDIT.private.json","AGGREGATE.json")}
    return names


def finish(evidence,passed,summary,errors):
    evidence.json("RESULT.json",{"schema":"backtrack-saved-audit-result-v1","passed":False,
        "pending_terminal":True,"numerical_checks_passed":passed,"summary":summary,"errors":errors,
        "completed_status_authority":"TERMINAL plus actual process exit0 and no failure override"})
    found=evidence.inventory()
    need(found==evidence.files,"Every written, partial, or untracked prefix must be accounted")
    evidence.json("OUTPUT_MANIFEST.json",{"schema":"backtrack-saved-audit-output-manifest-v1",
                                         "files":found,"intentions":evidence.intentions.copy()})
    evidence.json("TERMINAL.json",{"schema":"backtrack-saved-audit-terminal-v1","passed":passed,
        "manifest":evidence.files["OUTPUT_MANIFEST.json"],"result":evidence.files["RESULT.json"],
        "requires_real_exit_zero":True,"error_count":len(errors),"model_or_gradient_replayed":False})
    fd=os.open(evidence.root,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


def run(request_raw,request_stamp,request_path,sources,source_stats,modules,bindings):
    w=modules["audit_words"];io=modules["audit_originals"];numeric=modules["backtrack_audit_math"]
    request=strict(request_raw)
    need(set(request)=={"schema","reader_source_manifest_sha256",*ROLES,"output"},"Exact eight-field request")
    need(request["schema"]=="backtrack-saved-audit-request-v1"
         and request["reader_source_manifest_sha256"]==identity(sources["SOURCE_MANIFEST.json"])["sha256"],
         "New request mode and reader identity")
    paths=[Path(request[n]["path"]) for n in ROLES]
    need(len(set(paths))==len(paths),"Distinct complete original external roles")
    evidence=io.Evidence(Path(request["output"]),[ROOT,Path(request_path),*paths])
    errors=[];external={};external_stats={};summary={};completed=False
    try:
        evidence.put("REQUEST.original.json",request_raw)
        for n,b in sources.items():evidence.put("sources/"+n,b)
        evidence.json("SOURCE_BEFORE.json",{n:{"identity":identity(b),"stat":source_stats[n]} for n,b in sources.items()})
        for n,cap in ROLES.items():
            b,st=descriptor(request[n],cap);external[n]=b;external_stats[n]=st
            if n!="archive":evidence.put("external/"+n+".original.json",b)
        evidence.json("INPUT_BEFORE.json",{n:{"descriptor":request[n],"stat":external_stats[n]} for n in ROLES})
        archive=io.OriginalArchive(external["archive"],{k:request["archive"][k] for k in ("bytes","sha256")})
        cfg,binding,admission=modules["backtrack_audit_execution"].admit(archive,external,bindings)
        evidence.json("EXECUTION_BINDING.json",admission)
        evidence.json("ORIGINAL_MEMBERS.json",{"files":archive.index,"raw_bytes":archive.raw_bytes,
                                             "all_original_CRC_SHA_checked_before_scientific_semantics":True})
        inputs=modules["backtrack_audit_inputs"].admit(archive,cfg,binding)
        evidence.json("INPUT_AUDIT.json",inputs.summary)
        science=archive.view("science")
        baseline=numeric.aggregate(numeric.baseline_rows(inputs))
        need(baseline["mean_conditional_CE"]["hex_le"]=="47083934202ad23f"
             and baseline["pooled_CE"]["hex_le"]=="a0f8be63ff1ed23f","Exact original baseline F64 words")
        w.same(science.json("baseline/AGGREGATE.json"),baseline,"Independent original baseline aggregate")
        evidence.json("BASELINE_AGGREGATE.json",baseline)
        candidates={};parameters={};histograms={}
        for index,label in enumerate(LABELS):
            blocks,parameter=numeric.replay_proposal(science,inputs,index)
            evidence.json("candidates/"+label+"/PARAMETER_AUDIT.json",parameter)
            value,actual=numeric.candidate(science,inputs,label,blocks,cfg)
            evidence.json("candidates/"+label+"/ACTUAL_AUDIT.private.json",actual)
            evidence.json("candidates/"+label+"/AGGREGATE.json",value)
            candidates[label]=value;parameters[label]=parameter;histograms[label]=actual["policy_counts_histogram"]
        chosen=numeric.selection(science,baseline,candidates,inputs)
        evidence.json("SELECTION_AUDIT.json",chosen)
        integration=modules["backtrack_audit_execution"].integration(
            archive,cfg,inputs,chosen["selection"]["selected_label"])
        evidence.json("INTEGRATION_AUDIT.json",integration)
        def compact(a):
            return {k:a[k] for k in ("exact","mean_conditional_CE","pooled_CE")}
        summary={"schema":"backtrack-independent-saved-summary-v1","passed":True,
            "archive":identity(external["archive"]),
            "execution_source_manifest":identity(external["execution_source_manifest"]),
            "reader_source_manifest_sha256":request["reader_source_manifest_sha256"],
            "complete_scientific_files":1890,"candidate_checkpoints":3,"actual_trees":24,
            "payloads_independently_decoded":1824,"terminal_quality_records":1752,
            "physical_edges":1944,"policy_nodes":216,"gradient_coordinates":825228,
            "candidate_active_words_replayed":3*825228,"baseline":compact(baseline),
            "candidates":{k:compact(v) for k,v in candidates.items()},"selection":chosen["selection"],
            "candidate_parameter_outcomes":{k:{"changed_words":v["changed_words"],
                "clipped_coordinates":v["clipped_coordinates"],"checkpoint":v["checkpoint"]} for k,v in parameters.items()},
            "policy_counts_histograms":histograms,"quality_gate_is_a_fixed_engineering_condition_not_NDU_definition":True,
            "baseline_codec_quality_inherited_from_fixed_prior_audit":True,
            "new24trees_original_codec_quality_independently_recomputed":True,
            "CE_is_stable_F64_not_outward_or_Q32":True,"mean_conditional_selection_not_pooled":True,
            "training_cohort_selection_not_heldout_validation":True,"cross_target_pairings":0,
            "model_encoder_ODE_head_gradient_or_norm_reexecution":False,
            "native_collection_rechecked_here":False,"full_outputs_private":True}
        evidence.json("SUMMARY.json",summary)
        evidence.json("ORIGINAL_READ_ACCESS.json",{"reads":archive.accesses,
            "complete_member_hash_admission_preceded_scientific_reads":True})
        completed=True
    except BaseException as exc:
        err=exception(exc);errors.append(err);sys.stderr.write(err["traceback"]);sys.stderr.flush()
        try:evidence.json("AUDIT_FAILURE.original.json",err)
        except BaseException as failure:
            detail=exception(failure);errors.append(detail);sys.stderr.write(detail["traceback"]);sys.stderr.flush()
    finally:
        post={"sources":{},"external_inputs":{},"errors":[]}
        for n,b in sources.items():
            try:
                current,st=original(ROOT/n,262144)
                need(current==b and st==source_stats[n],"Reader source changed")
                post["sources"][n]={"identity":identity(current),"stat":st}
            except BaseException as exc:post["errors"].append(exception(exc))
        for n,b in external.items():
            try:
                current,st=descriptor(request[n],ROLES[n])
                need(current==b and st==external_stats[n],"External original changed")
                post["external_inputs"][n]={"identity":identity(current),"stat":st}
            except BaseException as exc:post["errors"].append(exception(exc))
        try:
            raw,st=original(request_path,65536)
            need(raw==request_raw and st==request_stamp,"Original request changed")
            post["request"]={"identity":identity(raw),"stat":st}
        except BaseException as exc:post["errors"].append(exception(exc))
        errors.extend(post["errors"])
        for err in post["errors"]:sys.stderr.write(err["traceback"])
        sys.stderr.flush()
        try:evidence.json("IDENTITIES_AFTER.json",post)
        except BaseException as exc:
            err=exception(exc);errors.append(err);sys.stderr.write(err["traceback"]);sys.stderr.flush()
    passed=completed and not errors and len(external)==len(ROLES)
    try:
        if passed:
            need(set(evidence.files)==successful_names(sources)-{"RESULT.json","OUTPUT_MANIFEST.json","TERMINAL.json"},
                 "Exact successful evidence namespace before terminal")
        finish(evidence,passed,summary,errors)
    except BaseException as exc:
        passed=False;err=exception(exc);sys.stderr.write(err["traceback"]);sys.stderr.flush()
        try:evidence.json("FINALIZATION_FAILURE.json",{"passed":False,"error":err,
                 "intentions":evidence.intentions,"actual_prefix":evidence.inventory()})
        except BaseException as last:sys.stderr.write(exception(last)["traceback"]);sys.stderr.flush()
    print(json.dumps({"passed":passed,"selected_label":summary.get("selection",{}).get("selected_label"),
        "error_count":len(errors),"source_manifest_sha256":request["reader_source_manifest_sha256"]},sort_keys=True))
    return 0 if passed else 1


def gate(output,manifest_sha,request_sha,sources,source_stats,modules):
    w=modules["audit_words"];io=modules["audit_originals"];root=Path(output)
    need(root.is_absolute() and root==root.resolve() and root.is_dir(),"Existing canonical evidence root")
    files={};total=0
    def fail(exc):raise exc
    for parent,dirs,names in os.walk(root,followlinks=False,onerror=fail):
        need(stat.S_ISDIR(Path(parent).lstat().st_mode)
             and all(stat.S_ISDIR((Path(parent)/d).lstat().st_mode) for d in dirs),"Real output directories")
        for name in names:
            p=Path(parent)/name;n=p.relative_to(root).as_posix();io.relative(n)
            b,_=original(p,4<<20);files[n]=b;total+=len(b)
            need(len(files)<=96 and total<=16<<20,"Complete bounded evidence")
    need("FINALIZATION_FAILURE.json" not in files,"No failure override")
    w.same(set(files),successful_names(sources),"Exact entire successful namespace")
    terminal=w.parse(files["TERMINAL.json"]);result=w.parse(files["RESULT.json"])
    manifest=w.parse(files["OUTPUT_MANIFEST.json"])
    w.same(terminal,{"schema":"backtrack-saved-audit-terminal-v1","passed":True,
        "manifest":identity(files["OUTPUT_MANIFEST.json"]),"result":identity(files["RESULT.json"]),
        "requires_real_exit_zero":True,"error_count":0,"model_or_gradient_replayed":False},
        "Exact final numerical-audit terminal")
    need(result["schema"]=="backtrack-saved-audit-result-v1" and result["passed"] is False
         and result["pending_terminal"] is True and result["numerical_checks_passed"] is True
         and result["errors"]==[],"Pending result plus successful terminal")
    w.same(result["summary"],w.parse(files["SUMMARY.json"]),"Whole summary binding")
    need(result["summary"]["passed"] is True,"Numerical audit completed")
    w.fields(manifest,("schema","files","intentions"),"Whole output manifest")
    w.same(manifest["schema"],"backtrack-saved-audit-output-manifest-v1","New reader manifest schema")
    indexed={n:identity(b) for n,b in files.items() if n not in ("TERMINAL.json","OUTPUT_MANIFEST.json")}
    w.same(manifest["files"],indexed,"All member bytes and exact namespace")
    need(len(manifest["intentions"])==len(indexed),"Every write intention accounted")
    w.same({r["name"]:{k:r[k] for k in ("bytes","sha256")} for r in manifest["intentions"]},
           indexed,"Every intended full write confirmed")
    need(identity(files["REQUEST.original.json"])["sha256"]==request_sha,"Externally fixed original request")
    request=w.parse(files["REQUEST.original.json"])
    need(request["reader_source_manifest_sha256"]==manifest_sha,"Request/source linkage")
    for n,b in sources.items():
        need(files["sources/"+n]==b,"Every complete source snapshot")
        current,st=original(ROOT/n,262144)
        need(current==b and st==source_stats[n],"Gate sources unchanged")
    before=w.parse(files["SOURCE_BEFORE.json"]);after=w.parse(files["IDENTITIES_AFTER.json"])
    w.same(after["sources"],before,"Reader sources complete before-after")
    w.same(after["errors"],[],"No incomplete final identities")
    initial=w.parse(files["INPUT_BEFORE.json"])
    w.same(set(initial),set(ROLES),"Every external original admitted")
    w.same(set(after["external_inputs"]),set(ROLES),"Every external original postchecked")
    for n in ROLES:
        w.same(initial[n]["descriptor"],request[n],"Original external descriptor")
        w.same(after["external_inputs"][n],{"identity":{k:request[n][k] for k in ("bytes","sha256")},
            "stat":initial[n]["stat"]},"Every external original byte/stamp before-after")
    w.same(after["request"]["identity"],identity(files["REQUEST.original.json"]),"Request postcheck identity")
    print(json.dumps({"schema":"backtrack-saved-audit-complete-evidence-v1","passed":True,
        "files":len(files),"bytes":total,"terminal":identity(files["TERMINAL.json"]),
        "output_manifest":identity(files["OUTPUT_MANIFEST.json"]),"request_sha256":request_sha,
        "source_manifest_sha256":manifest_sha,"all_original_file_SHA_and_namespace_checked":True,
        "numerical_reexecution":False,"model_reexecution":False,
        "actual_audit_process_exit_zero_must_be_bound_separately":True},sort_keys=True))
    return 0


def main():
    os.umask(0o077)
    need(not sys.flags.optimize and sys.flags.isolated and sys.dont_write_bytecode,
         "Use ordinary asserted isolated Python -I -B, never -O")
    parser=argparse.ArgumentParser()
    parser.add_argument("--mode",choices=("audit","gate"),required=True)
    parser.add_argument("--source-manifest-sha256",required=True)
    parser.add_argument("--request");parser.add_argument("--request-sha256",required=True)
    parser.add_argument("--output")
    args=parser.parse_args()
    sources,stats,modules,bindings=load_sources(args.source_manifest_sha256)
    if args.mode=="gate":
        need(args.output is not None and args.request is None,"Gate only needs output and fixed request SHA")
        return gate(args.output,args.source_manifest_sha256,args.request_sha256,sources,stats,modules)
    need(args.request is not None and args.output is None,"Audit output is only in the fixed request")
    raw,st=original(args.request,65536)
    need(identity(raw)["sha256"]==args.request_sha256,"Frozen original request")
    return run(raw,st,args.request,sources,stats,modules,bindings)


if __name__=="__main__":
    raise SystemExit(main())
