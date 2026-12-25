"""Independent byte-only S3 inventory, evidence extraction and publication packaging."""
import hashlib, io, json, lzma, os, resource, stat, sys, tarfile, time
from pathlib import Path

def need(value, name):
    if not value:
        raise ValueError(name)

def encoded(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)+"\n").encode()

def pin(raw, binary=False):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
        git_blob_sha1=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
        lines=None if binary else len(raw.decode("utf-8").splitlines()),binary=binary)

def smallpin(raw):
    return {k:pin(raw)[k] for k in ("bytes","sha256")}

def read(path, expected=None):
    path=Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path,"canonical_input")
    a=path.lstat()
    need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=16<<20,"bounded_single_link_input")
    raw=path.read_bytes();b=path.lstat()
    need(all(getattr(a,k)==getattr(b,k) for k in
        ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),"stable_complete_input")
    need(len(raw)==b.st_size and (expected is None or smallpin(raw)==expected),"pinned_complete_input")
    return raw

def inventory(root):
    names=[]
    for path in root.rglob("*"):
        need(not path.is_symlink() and (path.is_file() or path.is_dir()),"ordinary_inventory")
        if path.is_file():
            names.append(path.relative_to(root).as_posix())
            need(len(names)<=128,"bounded_frozen_inventory")
    return sorted(names)

def unwrap(value):
    return value.get("structuredContent") or json.loads(next(v["text"] for v in value["content"] if v["type"]=="text"))

def selected(value, keys):
    return {k:value[k] for k in keys}

def main():
    wall,cpu=time.perf_counter_ns(),time.process_time_ns()
    p=json.loads(sys.stdin.buffer.read((1<<20)+1));b=p["bindings"]
    need(hashlib.sha256(p["check_source"].encode()).hexdigest()==b["check_source_sha256"],"checker_source_identity")
    root=Path(b["frozen_root"]);parent=root.parent;out=parent/"non_science_delivery_v1"
    freeze_raw=read(root/"SOURCE_FREEZE.json",b["freeze"]);freeze=json.loads(freeze_raw)
    source_plan_raw=read(parent/"SOURCE_PLAN.json",b["source_plan"]);source_plan=json.loads(source_plan_raw)
    need(freeze["files"]==source_plan["files"]|{"execution/RUNTIME_EXTRA.json":b["runtime_extra"]}
         and len(source_plan["files"])==110 and len(freeze["files"])==111,"exact_110_to_111")
    expected=freeze["files"]|{"SOURCE_FREEZE.json":b["freeze"]}
    need(inventory(root)==sorted(expected) and len(expected)==112,"actual_112_members")
    frozen={name:read(root/name,value) for name,value in sorted(expected.items())}
    final_files={name:pin(raw) for name,raw in frozen.items()}
    metadata_raw=read(parent/"metadata_run_v1/RESULT.json",b["metadata_result"])
    metadata_manifest_raw=read(parent/"metadata_run_v1/MANIFEST.json",b["metadata_manifest"])
    metadata=json.loads(metadata_raw);extra=json.loads(frozen["execution/RUNTIME_EXTRA.json"])
    need(json.loads(metadata_manifest_raw)=={"RESULT.json":b["metadata_result"]},"metadata_exact_manifest")
    need(metadata["passed"] is True and metadata["errors"]==[] and metadata["source_members"]==111
         and metadata["source_freeze"]==b["freeze"] and metadata["runtime_extra"]==b["runtime_extra"]
         and metadata["scientific_imports"]==metadata["arrays_decoded"]==metadata["model_calls"]==0,
         "actual_metadata_only_success")
    need(metadata["retained_runtime_before"]==metadata["retained_runtime_after"]
         and metadata["upstream_before"]==metadata["upstream_after"],"saved_before_after_equal")
    need(len(extra["files"])==metadata["extra_runtime_members"]==703,"actual_runtime_member_count")
    actual={};public_h={}
    for stage,envelope in p["actual_records"].items():
        start,status,logs=(unwrap(envelope[k]) for k in ("start","status","read"))
        need(start["job"]["id"]==status["job_id"]==logs["job_id"]
             and status["exit_code"]==0 and status["state"]=="succeeded"
             and all(status[k] is True for k in ("output_complete","output_durable","terminal_publication_confirmed"))
             and logs["stdout"]["eof"] is logs["stderr"]["eof"] is True,"actual_stage_complete:"+stage)
        for channel in ("stdout","stderr"):
            row=logs[channel];raw=bytes.fromhex(row["bytes_hex"])
            need(row["offset"]==0 and row["size"]==row["next_offset"]==len(raw)
                 and raw==row["text"].encode() and status["log_bytes"][channel]==dict(seen=len(raw),stored=len(raw))
                 and status["log_errors"][channel] is None and status["log_synced"][channel] is True
                 and status["log_truncated"][channel] is False,"full_H_log:"+stage)
        request=envelope["request"]
        public_h[stage]=dict(job_id=status["job_id"],request_digest=start["job"]["request_digest"],
            request={k:v for k,v in request.items() if k in
                ("host","executable","args","cwd","idempotency_key","timeout_seconds","cpu_quota_percent","memory_max_bytes","nice")},
            stdin_sha256=hashlib.sha256(request.get("stdin","").encode()).hexdigest(),
            status=selected(status,("state","exit_code","timed_out","cancelled","automatic_retry",
                "output_complete","output_durable","terminal_publication_confirmed","log_bytes","log_synced","log_truncated","log_errors")),
            stdout=logs["stdout"],stderr=logs["stderr"])
        actual[stage]=json.loads(logs["stdout"]["text"])
    need(actual["readonly_admission"]["actual_source_input_files_read"]==135
         and actual["assembly"]["files"]==110 and actual["assembly"]["source_plan"]==b["source_plan"]
         and actual["metadata"]["source_freeze"]==b["freeze"],"same_stage_output_identities")
    out.mkdir(exist_ok=False);control=parent/"control_v1";control.mkdir(exist_ok=False)
    published={}
    def put(name,raw,binary=False,publish=True):
        path=out/name;path.parent.mkdir(parents=True,exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        need(path.read_bytes()==raw,"full_created_readback:"+name)
        info=pin(raw,binary)
        if publish: published[name]=info
        return info
    def save(name,value):
        return put(name,encoded(value))
    private_raw=encoded(p["actual_records"])
    with (control/"ACTUAL_NON_SCIENCE.private.json").open("xb") as stream:
        stream.write(private_raw);stream.flush();os.fsync(stream.fileno())
    need((control/"ACTUAL_NON_SCIENCE.private.json").read_bytes()==private_raw,"private_exact_raw_record")
    put("CHECK_SOURCE.py",p["check_source"].encode())
    save("INPUT_BINDINGS.json",b)
    save("FINAL_FILES.json",dict(frozen_root=str(root),files=final_files,source_freeze=b["freeze"],
        actual_members=112,actual_bytes=sum(map(len,frozen.values())),all_full_byte_pins_equal=True))
    put("SOURCE_PLAN.json",source_plan_raw)
    put("METADATA_RESULT.json",metadata_raw)
    put("METADATA_MANIFEST.json",metadata_manifest_raw)
    save("ACTUAL_H_PUBLIC.json",dict(stages=public_h,private_envelope=smallpin(private_raw),
        projection="Whitelisted request/status/log fields; raw MCP records stay private."))
    training=metadata["upstream_before"]["actual_training_inputs"]
    retained=metadata["retained_runtime_before"]
    runtime_names=set(extra["files"])
    io_summary=dict(precheck=actual["readonly_admission"],
        assembly=dict(source_input_files=135,source_input_bytes=1587402,assembled_files=110,
            assembled_bytes=sum(v["bytes"] for v in source_plan["files"].values()),
            scope="Input bytes match the successful read-only admission; assembler also rereads its complete created files."),
        metadata=dict(cpu_before_seal_ns=metadata["cpu_before_seal_ns"],
            wall_before_seal_ns=metadata["wall_before_seal_ns"],training_files_per_scan=len(training),
            training_bytes_per_scan=sum(v["bytes"] for v in training.values()),training_completed_scans=2,
            training_hash_logical_bytes=2*sum(v["bytes"] for v in training.values()),
            retained_runtime_files_per_scan=len(retained),
            retained_runtime_bytes_per_scan=sum(v["bytes"] for v in retained.values()),retained_runtime_completed_scans=2,
            retained_runtime_hash_logical_bytes=2*sum(v["bytes"] for v in retained.values()),
            extra_runtime_files_per_scan=len(extra["files"]),extra_runtime_completed_scans=2,
            extra_runtime_bytes_per_scan=sum(v["bytes"] for v in extra["files"].values()),
            extra_runtime_hash_logical_bytes=2*sum(v["bytes"] for v in extra["files"].values()),
            scope="Logical complete-file hash traffic from the fixed successful before/after code path; not physical disk bytes or total syscalls. Other source/helper reads and final seal writes are additional."),
        runtime_scope=dict(ctypes_layout_bound="/usr/lib/python3.14/ctypes/_layout.py" in runtime_names,
            members=703,scope="stdlib .py/.so and eleven NumPy RNG files; no all-Torch-dependencies claim"),
        scientific_imports=0,arrays_decoded=0,model_calls=0,new_cost_vectors=0,new_LP_solves=0,
        prelaunch_started=False,collector_started=False)
    save("STAGE_IO_SUMMARY.json",io_summary)
    groups=[];pending=[];lines=0
    for name,row in final_files.items():
        need(row["lines"]<500,"single_frozen_file_below_500_lines")
        if pending and lines+row["lines"]>=500:
            groups.append(dict(files=pending,changed_lines=lines));pending=[];lines=0
        pending.append(name);lines+=row["lines"]
    if pending: groups.append(dict(files=pending,changed_lines=lines))
    save("FROZEN_PATCH_GROUPS.json",dict(groups=groups,scope="Whole-file additions for all 112 files; root may reuse byte-identical published paths."))
    archive_members={"frozen/"+k:v for k,v in frozen.items()}
    archive_members.update({"SOURCE_PLAN.json":source_plan_raw,"metadata/RESULT.json":metadata_raw,
                            "metadata/MANIFEST.json":metadata_manifest_raw})
    buffer=io.BytesIO()
    with tarfile.open(fileobj=buffer,mode="w",format=tarfile.USTAR_FORMAT) as tar:
        for name,raw in sorted(archive_members.items()):
            info=tarfile.TarInfo(name);info.size=len(raw);info.mtime=info.uid=info.gid=0;info.mode=0o644
            tar.addfile(info,io.BytesIO(raw))
    raw_tar=buffer.getvalue();archive=lzma.compress(raw_tar,preset=6)
    archive_pin=put("FULL_NON_SCIENCE.tar.xz",archive,True,False)
    decoder=lzma.LZMADecompressor(memlimit=128<<20)
    raw=decoder.decompress(archive,max_length=16<<20)
    need(decoder.eof and not decoder.unused_data and raw==raw_tar,"full_archive_stream_equal")
    with tarfile.open(fileobj=io.BytesIO(raw),mode="r:") as tar:
        members=tar.getmembers()
        need([v.name for v in members]==sorted(archive_members),"complete_115_members")
        for member in members:
            need(member.isfile() and tar.extractfile(member).read()==archive_members[member.name],"full_member_bytes_equal")
    save("ARCHIVE_MEMBERS.json",dict(archive=archive_pin,files={k:smallpin(v) for k,v in archive_members.items()},
        members=115,all_full_bytes_equal=True))
    parts=[]
    for index,offset in enumerate(range(0,len(archive),196608)):
        name="parts/FULL_NON_SCIENCE.part"+str(index).zfill(4)+".bin"
        info=put(name,archive[offset:offset+196608],True)
        parts.append(dict(sequence=index,offset=offset,path=name,**info))
    need(b"".join((out/v["path"]).read_bytes() for v in parts)==archive,"complete_parts_equal")
    save("PARTS_MANIFEST.json",dict(archive=archive_pin,part_bytes=196608,parts=parts,
        reassembled_bytes=len(archive),reassembled_sha256=archive_pin["sha256"],full_reassembly_equal=True))
    for name,raw in frozen.items():
        need(read(root/name)==raw,"frozen_unchanged_after_delivery")
    need(inventory(root)==sorted(expected),"final_inventory_unchanged")
    for path,raw in ((parent/"SOURCE_PLAN.json",source_plan_raw),(parent/"metadata_run_v1/RESULT.json",metadata_raw),
                     (parent/"metadata_run_v1/MANIFEST.json",metadata_manifest_raw)):
        need(read(path)==raw,"metadata_original_unchanged")
    future=[source_plan["locations"][k] for k in ("science_prelaunch_output","science_prelaunch_cache")]
    future+=list(source_plan["locations"]["science"].values())
    need(all(not Path(v).exists() and not Path(v).is_symlink() for v in future),"science_locations_still_absent")
    need(not any(Path(source_plan["locations"]["metadata_cache"]).iterdir()),"metadata_cache_still_empty")
    save("READBACK.json",dict(stage_counts=[110,111,112],all_112_full_bytes_equal=True,
        archive_members=115,all_archive_member_bytes_equal=True,all_parts_reassembled_equal=True,
        original_plan_and_metadata_unchanged=True,metadata_cache_empty=True,science_locations_absent=future,
        new_scientific_executions=0))
    usage=resource.getrusage(resource.RUSAGE_SELF)
    save("BYTE_CHECK_COST.json",dict(cpu_ns=time.process_time_ns()-cpu,wall_ns=time.perf_counter_ns()-wall,
        maxrss_KiB=usage.ru_maxrss,inblock=usage.ru_inblock,oublock=usage.ru_oublock,
        scope="Byte checker entry through archive/parts and final-original readback; final report/manifest/H excluded."))
    report=p["report"].replace("@@ARCHIVE_BYTES@@",str(len(archive))).replace("@@ARCHIVE_SHA@@",archive_pin["sha256"])
    report=report.replace("@@PARTS@@",str(len(parts))).replace("@@FULL_GROUPS@@",str(len(groups)))
    put("REPORT_ZH.md",report.encode())
    save("MANIFEST.json",dict(files=published.copy(),frozen_files_manifest="FINAL_FILES.json",
        local_archive_only=archive_pin,private_raw_published=False,
        scope="Listed public delivery files plus MANIFEST.json; actual frozen 112 files are independently listed."))
    print(json.dumps(dict(delivery=str(out),freeze=b["freeze"],files=112,source_bytes=sum(map(len,frozen.values())),
        manifest=published["MANIFEST.json"],final_files=published["FINAL_FILES.json"],
        archive=archive_pin,parts=len(parts),private_actual=smallpin(private_raw),
        new_scientific_executions=0),sort_keys=True))

if __name__=="__main__":
    main()
