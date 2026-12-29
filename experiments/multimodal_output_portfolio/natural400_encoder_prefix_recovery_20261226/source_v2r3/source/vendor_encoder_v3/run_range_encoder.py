"""One separately published public-only encoder profile. No phase chaining or retries."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import resource
import shutil
import stat
import sys
import time
import traceback
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fresh_io import canonical, parse, stable, write, Output
from range_encode_common import need, identity, PublicReader, COMMIT

def source_originals(root, expected):
    mf = stable(root/"SOURCE_MANIFEST.json", 1024*1024)
    need(sha256(mf).hexdigest() == expected, "New published source manifest")
    value = parse(mf)
    need(value.get("schema") == "natural400.ranged-encoder.source.v3", "New source profile")
    originals = {"SOURCE_MANIFEST.json": mf}
    for row in value["members"]:
        name = row["path"]
        need(type(name) is str and re.fullmatch(r"[A-Za-z0-9_.-]+", name) is not None
             and name not in originals, "Unique flat source filename")
        raw = stable(root/name, 1024*1024)
        need(identity(raw) == {k: row[k] for k in ("bytes","sha256")}, "Full source byte identity")
        originals[name] = raw
    need(set(p.name for p in root.iterdir()) == set(originals)
         and sum(map(len,originals.values())) <= 2*1024*1024, "Exact bounded source closure")
    return originals

def streamed(path, cap):
    path = Path(path)
    need(not any(p.is_symlink() for p in (path,*path.parents)), "Nonsymlink output original")
    h = sha256(); size = 0
    with path.open("rb") as handle:
        a = os.fstat(handle.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= cap,
             "Bounded singly linked original")
        for chunk in iter(lambda:handle.read(1048576),b""):
            size += len(chunk); h.update(chunk)
        b = os.fstat(handle.fileno())
    token = lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(token(a) == token(b) and size == a.st_size, "Original changed while hashing")
    return {"bytes":size,"sha256":h.hexdigest()}

def preserve(root, plan, primary, errors):
    members = {}
    for path in sorted(root.rglob("*")):
        need(not path.is_symlink(), "No symlink in original prefix")
        if path.is_file():
            members[path.relative_to(root).as_posix()] = streamed(path,plan["archive_bytes"])
    need(sum(v["bytes"] for v in members.values()) <= plan["archive_bytes"], "Frozen complete prefix extent")
    mf = canonical({"schema":"natural400.ranged-encoder.prefix.v2","members":members,
                    "primary_error":primary,"finalization_errors":list(errors)})
    members["FULL_PREFIX_MANIFEST.json"] = write(root/"FULL_PREFIX_MANIFEST.json",mf)
    temporary = Path(str(root)+".original.partial.zip")
    final = Path(str(root)+".original.zip")
    need(not final.exists(), "One new original archive")
    with temporary.open("xb") as target:
        with zipfile.ZipFile(target,"w",compression=zipfile.ZIP_STORED,allowZip64=True) as archive:
            for name in sorted(members):
                archive.write(root/name,name)
        target.flush();os.fsync(target.fileno())
    need(temporary.stat().st_size <= plan["archive_bytes"], "Archive byte cap")
    with zipfile.ZipFile(temporary) as archive:
        need(len(archive.infolist()) == len(members) and set(archive.namelist()) == set(members),
             "Exact original archive membership")
        for name, record in members.items():
            h=sha256();n=0
            with archive.open(name) as handle:
                for chunk in iter(lambda:handle.read(1048576),b""):
                    n+=len(chunk);h.update(chunk)
            need({"bytes":n,"sha256":h.hexdigest()} == record, "Every original archive member SHA/CRC/EOF")
    os.rename(temporary,final)
    fd=os.open(str(final.parent),os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return {"path":str(final),**streamed(final,plan["archive_bytes"]),
            "members":len(members),"all_member_SHA_CRC_EOF":True,
            "private_target_payloads_in_archive":False}

def main():
    parser=argparse.ArgumentParser()
    for name in ("source-manifest","commit","publication","inputs","inputs-sha256"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    originals=source_originals(root,args.source_manifest)
    plan=parse(originals["PLAN_FIXED.json"])
    need(plan["schema"]=="natural400.ranged-encoder.plan.v3"
         and str(root)==plan["source_root"] and sys.flags.isolated and sys.dont_write_bytecode,
         "Frozen isolated bytecode-disabled encoder entry")
    outroot=Path(plan["output"])
    need(outroot.is_absolute() and outroot.resolve()==outroot
         and outroot.parent==Path(plan["workspace"]) and outroot.parent.is_dir(),
         "One new explicitly owned encoder output")
    need(shutil.disk_usage(outroot.parent).free>=plan["free_bytes"],"Original preservation free-space gate")
    os.umask(0o077)
    output=Output(outroot,plan["work_seconds"],plan["output_bytes"])
    primary=None;errors=[];store=None;encoded=None;proof=None;archive=None
    job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
    def record_error(stage,error):
        row={"stage":stage,"type":type(error).__name__,"message":str(error)}
        errors.append(row)
        try:sys.stderr.write(canonical(row).decode());sys.stderr.flush()
        except BaseException:pass
    try:
        for name,raw in originals.items():output.put("source/"+name,raw)
        pubraw=stable(args.publication,262144)
        output.put("ROOT_ACTUAL_PUBLICATION.original.json",pubraw)
        pub=parse(pubraw)
        need(pub.get("schema")=="natural400.ranged-encoder.root-publication.v3"
             and pub.get("actual_source_commit")==args.commit and COMMIT.fullmatch(args.commit)
             and pub.get("source_manifest_sha256")==args.source_manifest
             and pub.get("all_source_bytes_verified") is True and pub.get("execution_authorized") is True
             and pub.get("host")=="desktop" and pub.get("role")=="encode_public_range_cohort"
             and pub.get("output")==str(outroot)
             and pub.get("normal_h_idempotency_key")==plan["normal_h_idempotency_key"]
             and pub.get("input_binding_sha256")==args.inputs_sha256
             and pub.get("all_sixteen_producers_accepted_by_root") is True
             and pub.get("model_complete_success_accepted_by_root") is True
             and pub.get("environment_complete_success_accepted_by_root") is True
             and not pub.get("source_only_template",False),
             "Actual root review/source/complete predecessors/one-run authority")
        inputs_raw=stable(args.inputs,2*1024*1024)
        output.put("INPUT_BINDING.original.json",inputs_raw)
        need(sha256(inputs_raw).hexdigest()==args.inputs_sha256, "Actual frozen complete input binding")
        inputs=parse(inputs_raw)
        need(type(inputs) is dict and set(inputs)=={"schema","rows","environment","model"}
             and inputs["schema"]=="natural400.ranged-encoder.inputs.v3",
             "Public-only encoder inputs; no private root, annotation, target or scorer argument")
        need(type(job) is str and bool(job)
             and not [k for k in os.environ if k.startswith("HEPTA_") and k!="HEPTA_RUNTIME_JOB_ID"],
             "Preserve the one normally inherited job identity")
        affinity=sorted(os.sched_getaffinity(0));need(bool(affinity),"Available CPU")
        os.sched_setaffinity(0,{affinity[0]})
        if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
        requested={"CPU":(plan["cpu_seconds"],plan["cpu_seconds"]+30),
                   "AS":(plan["memory_bytes"],)*2,"FSIZE":(plan["archive_bytes"],)*2,
                   "NOFILE":(128,128),"CORE":(0,0)}
        actual={}
        for name,wanted in requested.items():
            resource.setrlimit(getattr(resource,"RLIMIT_"+name),wanted)
            actual[name]=list(resource.getrlimit(getattr(resource,"RLIMIT_"+name)))
            need(actual[name]==list(wanted),"Actual resource-limit readback")
        for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
                    "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","RAYON_NUM_THREADS"):
            os.environ[key]="1"
        output.json("ADMISSION.json",{"role":"encode_public_range_cohort","normal_job":job,
            "actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest,
            "publication_sha256":sha256(pubraw).hexdigest(),"input_binding_sha256":args.inputs_sha256,
            "requested_plan":plan,"requested_rlimits":{k:list(v) for k,v in requested.items()},
            "actual_rlimits":actual,"affinity":sorted(os.sched_getaffinity(0)),
            "nice":os.getpriority(os.PRIO_PROCESS,0),"old_prepare_profile_executed":False,
            "root_predecessor_authority_is_not_cryptographic_attestation":True})
        reader=PublicReader(output)
        from range_encoder_assets import environment,model
        api,lock=environment(inputs["environment"],originals,reader,output)
        modelroot=model(inputs["model"],originals,reader,output)
        from range_public_cohort import aggregate
        observed,observed_desc,cohort=aggregate(inputs["rows"],originals,reader,output)
        output.json("ALL_PUBLIC_INPUTS_READY.json",{
            "complete_rows":16,"public_payloads":64,"observed_manifest":observed_desc,
            "cohort_source_manifest_sha256":parse(observed)["preparation_identity"]["cohort_source_manifest_sha256"],
            "public_control_bytes_read":reader.control_bytes,"public_payload_bytes_read":reader.payload_bytes,
            "target_reads":0,"model_forwards_so_far":0})
        from n4_retention import Store
        store=Store(outroot/"returns",seconds=plan["work_seconds"],raw_cap=plan["return_raw_bytes"])
        store.deadline=min(store.deadline,output.deadline)
        from fresh_encode import run
        encoded=run(outroot,observed,observed_desc["sha256"],modelroot,api,lock,output=output,store=store)
        # Retain the complete actual return before any extra successful-result assertion.
        output.json("ENCODER_RETURN.original.json",encoded)
        store.close();store=None
        from range_encoder_success import read_success
        proof=read_success(outroot,encoded,observed,output.check)
        output.json("SAVED_RETURN_READBACK.json",proof)
        output.json("RESULT.json",{"schema":"natural400.ranged-encoder.result.v2","status":"PASSED",
            "actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest,
            "input_binding_sha256":args.inputs_sha256,"normal_job":job,
            "result":encoded,"saved_readback_complete":proof["passed"],
            "all_public_source_rows":16,"public_payloads":64,"target_reads":0,
            "new_model_training":False,"old_failed_producers_relabelled":False})
    except BaseException as error:
        primary={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
        try:output.json("FAILURE.json",primary)
        except BaseException as other:record_error("failure_retention",other)
    finally:
        if store is not None:
            try:store.close()
            except BaseException as other:record_error("return_store_close",other)
        try:
            after={name:identity(stable(root/name,1024*1024)) for name in originals}
            same=after=={name:identity(raw) for name,raw in originals.items()}
            output.json("SOURCE_AFTER.json",{"same":same,"files":after})
            need(same,"Frozen source changed")
        except BaseException as other:record_error("source_after",other)
        try:need(os.environ.get("HEPTA_RUNTIME_JOB_ID")==job,"Normal job identity changed")
        except BaseException as other:record_error("normal_job_after",other)
        try:output.finish("PASSED" if primary is None and not errors else "FAILED",
            None if primary is None and not errors else {"primary":primary,"finalization_errors":list(errors)})
        except BaseException as other:record_error("phase_finalization",other)
        try:archive=preserve(outroot,plan,primary,errors)
        except BaseException as other:record_error("full_prefix_archive",other)
    passed=primary is None and not errors and archive is not None and proof is not None
    receipt={"schema":"natural400.ranged-encoder.receipt.v2","status":"PASSED" if passed else "FAILED",
        "normal_job_before":job,"normal_job_after":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
        "actual_source_commit":args.commit,"source_manifest_sha256":args.source_manifest,
        "input_binding_sha256":args.inputs_sha256,"primary_error":primary,
        "finalization_errors":errors,"original_archive":archive,"target_reads":0,
        "normal_exit0_complete_durable_required_separately":True,"automatic_retry":False}
    try:write(outroot/"RECEIPT.json",canonical(receipt))
    except BaseException as other:
        record_error("receipt",other);passed=False
    print(canonical({"status":"PASSED" if passed else "FAILED","normal_job":job,
        "source_manifest_sha256":args.source_manifest,"original_archive":archive,
        "target_reads":0,"actual_foundation_forwards":64 if passed else None}).decode(),end="",flush=True)
    return 0 if passed else 1

if __name__=="__main__":raise SystemExit(main())
