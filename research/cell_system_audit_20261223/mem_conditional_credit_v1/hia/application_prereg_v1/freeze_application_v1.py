"""Metadata-only exact application packet and constant binding. No candidate imports."""
import argparse, ast, difflib, gzip, hashlib, io, json, os, stat, tarfile, time, traceback
from pathlib import Path, PurePosixPath
BASE = Path("/home/qian-qi/hepta-cell-fcf2-mem-direct-quarter-20261223-v1")
RAW = BASE / "cloud-build-retained-v1/raw"
SOURCE_SHA = "25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e"
BUILD_SHA = "6d648b23bfa7a50c6e126fac4265ae47a066501a1d26fe8e9380934694f79509"
LIBRARY_SHA = "aeeeaf8824a93a13626c59d3bc26d91c7485c9111919a6049e0f19c052830571"
OBJECT_SHA = "d4d54fbfc7dffae146e0f5f375c52260ea0044fe58b27c8141e81f4223fb1b11"
FRAME_SHA = "fe01ddf650d2fbb5591a0b2d7c5b09646fc4df6e20e4539af614d53dcdbc44c8"
ADMISSION_SHA = "75282a3d0d66d4466a6a1c3103b5901e2ed2b17c9899f8304ef3c281434eff76"
COLLECTION_SHA = "a9df512b81555530a2d41961473d662c2115a244a72469955c0a7cbb2207596c"
DRAFT_SHA = "1e345e3b89f425ca0699a2469a97c2f825526eb38c3bff3e6a4fb71467f74d13"
CONTRACT_SHA = "6015edc2353f663070bbaa6acff27dac1aa2d2f3851efa5446257b4f73853677"
REQUEST = "cell-fcf2-mem-direct-quarter-qualification-v1"
FIELDS = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
ORIGINALS = {}
def need(value, why):
    if not value: raise ValueError(why)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def encode(value): return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode()
def parse(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, "duplicate JSON key"); value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=lambda _: need(False, "nonfinite JSON"))
def safe(path):
    need(path.is_absolute() and ".." not in path.parts, "absolute normalized path")
    need(all(not p.is_symlink() for p in (path,*path.parents)), "symlink path")
def read(path, maximum, expected=None, size=None, remember=True):
    safe(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=maximum,"bounded regular single-link input")
        raw=stream.read(maximum+1); after=os.fstat(stream.fileno())
    current=path.lstat(); identity=tuple(getattr(before,k) for k in FIELDS)
    need(identity==tuple(getattr(after,k) for k in FIELDS)==tuple(getattr(current,k) for k in FIELDS),"input changed")
    need(len(raw)==before.st_size and (expected is None or sha(raw)==expected)
         and (size is None or len(raw)==size),"input byte identity")
    if remember:
        need(str(path) not in ORIGINALS or ORIGINALS[str(path)]==(raw,identity),"input drift")
        ORIGINALS[str(path)]=(raw,identity)
    return raw,identity
def put(path,raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True); safe(path)
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
def doc(path,value): put(path,encode(value))
def pin(path,raw): return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}
def relative(name):
    need(type(name) is str and name and "\\" not in name and "\0" not in name,"member name")
    p=PurePosixPath(name)
    need(not p.is_absolute() and name==p.as_posix() and all(x not in ("",".","..","__pycache__") for x in p.parts)
         and p.suffix!=".pyc","safe relative name")
    return p
def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--output",type=Path,required=True); args=parser.parse_args()
    need(__debug__,"unoptimized Python"); os.umask(0o077); out=args.output; safe(out)
    need(not out.exists(),"create-only output"); out.mkdir(mode=0o700); started=time.monotonic_ns()
    answer={"schema":"hepta.mem.direct-quarter.application-freeze.v1","status":"FAIL",
            "candidate_imports":0,"render_calls":0,"compiler_calls":0,"application_calls":0,"cloud_plan_calls":0,"model_calls":0}
    try:
        raw,_=read(RAW.parent/"COLLECTION_CHECK_V1.json",16384,COLLECTION_SHA,2717); collected=parse(raw)
        need(collected["status"]=="PASS_RETAINED_BYTES_ONLY" and collected["members"]==324
             and collected["source_files_verified"]==23 and collected["compiler_sources_verified"]==254
             and collected["retained_compiler_call_interval"]==[1,1] and collected["retained_application_calls"]==0
             and collected["all_original_before_after_pins_equal"] is True,"actual collection gate")
        manifest_raw,_=read(RAW/"candidate/SOURCE_MANIFEST_V1.json",16384,SOURCE_SHA,4609)
        rows=parse(manifest_raw)["source_files"]
        need(len(rows)==23 and len({x["path"] for x in rows})==23,"exact scientific source roster")
        members={"candidate/SOURCE_MANIFEST_V1.json":manifest_raw}
        for row in rows:
            name=str(relative(row["path"])); raw,_=read(RAW/"candidate"/name,2<<20,row["sha256"],row["bytes"])
            members["candidate/"+name]=raw
        for name,size,digest in (("BUILD_RESULT.json",3625,BUILD_SHA),("libmem_direct_quarter.so",17256,LIBRARY_SHA),("direct_quarter.o",8016,OBJECT_SHA)):
            raw,_=read(RAW/"build"/name,2<<20,digest,size); members["build/"+name]=raw
        build=parse(members["build/BUILD_RESULT.json"])
        need(build["status"]=="PASS" and build["stage"]=="build" and build["source_manifest_sha256"]==SOURCE_SHA
             and build["compiler_f0_call_interval"]==[1,1] and build["application_f0_calls"]==0
             and build["result"]["library"]["sha256"]==LIBRARY_SHA and build["result"]["library"]["bytes"]==17256,"build lineage")
        frame_path=BASE/"actual-frame-review-v1/FRAME_CHECK_V1.json"
        admission_path=BASE/"actual-frame-review-v1/ELF_ADMISSION_V1.json"
        frame_raw,_=read(frame_path,65536,FRAME_SHA,3681)
        admission_raw,_=read(admission_path,16384,ADMISSION_SHA,1704)
        frame,admission=parse(frame_raw),parse(admission_raw)
        need(frame["status"]=="PASS_READ_ONLY" and frame["library_sha256"]==LIBRARY_SHA
             and frame["object_sha256"]==OBJECT_SHA and frame["object_library_text_equal"] is True
             and frame["DT_NEEDED"]==[] and frame["no_application_execution"] is True
             and frame["new_compiler_f0"]==frame["new_application_f0"]==0
             and frame["maximum_native_call_stack_bytes"]==4496,"actual frame result")
        need(frame["original_pins"]==collected["actual_frame_files"],"same five collected actual originals")
        for item in frame["original_pins"].values():
            read(Path(item["path"]),4<<20,item["sha256"],item["bytes"])
        need(admission["schema"]=="hepta.mem.direct-quarter.elf-admission.v1"
             and admission["decision"]=="GO_STATIC_ACTUAL_ARTIFACT" and admission["source_manifest_sha256"]==SOURCE_SHA
             and admission["build_result_sha256"]==BUILD_SHA and admission["library_sha256"]==LIBRARY_SHA
             and admission["library_bytes"]==17256 and admission["native_stack_upper_bytes"]==4496
             and admission["DT_NEEDED"]==[] and admission["object_sha256"]==OBJECT_SHA
             and admission["frame_review"]==pin(frame_path,frame_raw)
             and admission["module"]=="mem_direct_bias_quarter_q24_v1" and admission["application_return"]=="u32","root artifact admission")
        members["review/FRAME_CHECK_V1.json"]=frame_raw; members["review/ELF_ADMISSION_V1.json"]=admission_raw
        need(len(members)==29,"exact original packet content")
        content={"schema":"hepta.mem.direct-quarter.application-content.v1","source_manifest_sha256":SOURCE_SHA,
                 "request_id":REQUEST,"members":[{"path":name,"bytes":len(raw),"sha256":sha(raw)} for name,raw in sorted(members.items())],
                 "scope":"29 original byte sequences; original BUILD_RESULT paths are not rewritten."}
        content_raw=encode(content); members["INPUT_CONTENT_MANIFEST_V1.json"]=content_raw
        expanded=sum(map(len,members.values()))
        need(len(members)==30 and expanded<=2<<20,"bounded 30-member packet")
        memory=io.BytesIO()
        with gzip.GzipFile(fileobj=memory,mode="wb",mtime=0,filename="") as zipped:
            with tarfile.open(fileobj=zipped,mode="w") as archive:
                for name,raw in sorted(members.items()):
                    relative(name); need(len(raw)<=2<<20,"member bound")
                    info=tarfile.TarInfo(name); info.size,info.mode,info.mtime=len(raw),0o600,0
                    archive.addfile(info,io.BytesIO(raw))
        packet=memory.getvalue(); need(0<len(packet)<=4<<20,"private packet extent")
        with tarfile.open(fileobj=io.BytesIO(packet),mode="r:gz") as archive:
            items=archive.getmembers()
            need(len(items)==30 and {x.name for x in items}==set(members),"packet member set")
            for item in items:
                need(item.isfile() and not item.issparse() and not item.pax_headers and item.linkname==""
                     and archive.extractfile(item).read()==members[item.name],"packet exact member roundtrip")
        for name,raw in sorted(members.items()): put(out/"input"/name,raw)
        put(out/"APPLICATION_INPUT_V1.tar.gz",packet)
        draft_path=BASE/"application-cloud-draft-v1/CLOUD_QUALIFICATION_DRAFT_V1.py"
        draft_raw,_=read(draft_path,65536,DRAFT_SHA,24780); draft=draft_raw.decode()
        replacements=[
            ("BUILD_SHA = LIBRARY_SHA = OBJECT_SHA = FRAME_SHA = ADMISSION_SHA = None",
             "\n".join(f'{key} = "{value}"' for key,value in (("BUILD_SHA",BUILD_SHA),("LIBRARY_SHA",LIBRARY_SHA),
                        ("OBJECT_SHA",OBJECT_SHA),("FRAME_SHA",FRAME_SHA),("ADMISSION_SHA",ADMISSION_SHA)))),
            ("CONTENT_SHA = INPUT_SHA = None",f'CONTENT_SHA = "{sha(content_raw)}"\nINPUT_SHA = "{sha(packet)}"'),
            ("LIBRARY_BYTES = INPUT_BYTES = INPUT_EXPANDED_BYTES = NATIVE_STACK_UPPER = None",
             f"LIBRARY_BYTES = 17256\nINPUT_BYTES = {len(packet)}\nINPUT_EXPANDED_BYTES = {expanded}\nNATIVE_STACK_UPPER = 4496"),
            ("STATIC_DRAFT_NOT_EXECUTABLE = True","STATIC_DRAFT_NOT_EXECUTABLE = False")]
        bound=draft
        for old,new in replacements:
            need(bound.count(old)==1 and new not in bound,"unique parameterization")
            bound=bound.replace(old,new,1)
        restored=bound
        for old,new in reversed(replacements):
            need(restored.count(new)==1,"unambiguous inverse parameterization"); restored=restored.replace(new,old,1)
        need(restored==draft,"only four fixed constant groups may change")
        ast.parse(bound,filename="CLOUD_QUALIFICATION_V1.py"); bound_raw=bound.encode()
        put(out/"CLOUD_QUALIFICATION_V1.py",bound_raw)
        diff="".join(difflib.unified_diff(draft.splitlines(True),bound.splitlines(True),
                     fromfile="original/CLOUD_QUALIFICATION_DRAFT_V1.py",tofile="bound/CLOUD_QUALIFICATION_V1.py"))
        put(out/"DRAFT_TO_BOUND_V1.diff",diff.encode())
        contract_raw,_=read(BASE/"application-cloud-draft-v1/APPLICATION_CONTRACT_DRAFT_V1_ZH.md",16384,CONTRACT_SHA,6050)
        put(out/"source_review/APPLICATION_CONTRACT_DRAFT_V1_ZH.md",contract_raw)
        go={"schema":"hepta.mem.direct-quarter.cloud-application-scope.v1","decision":"PENDING_ROOT_APPLICATION_EXECUTION",
            "request_id":REQUEST,"stage":"application_qualification","wrapper_sha256":sha(bound_raw),
            "source_manifest_sha256":SOURCE_SHA,"build_result_sha256":BUILD_SHA,"library_sha256":LIBRARY_SHA,
            "object_sha256":OBJECT_SHA,"frame_review_sha256":FRAME_SHA,"artifact_admission_sha256":ADMISSION_SHA,
            "maximum_native_call_stack_bytes":4496,"derive_child_go_from_actual_cloud_python_and_output":True,
            "compiler_f0_max":0,"application_f0_exact":33,"host_rejections_exact":6,
            "application_runner_wall_seconds":120,"qualification_child_wall_seconds":30,"retained_checker_wall_seconds":30,
            "retained_qualification_logical_bytes_max":8388608,"automatic_retry":False,
            "provider":"colab","account":"qiqian","resource_profile":"private-ml-cpu600-as16g-art96m-v1"}
        doc(out/"ROOT_SCOPE_GO_TEMPLATE_V1.json",go)
        private={"schema":"hepta-private-input-manifest-v1","owning_task":REQUEST,"is_private":True,
                 "license_name":"private-task-research-use","total_bytes":None,
                 "files":[{"name":"APPLICATION_INPUT_V1.tar.gz",**pin(out/"APPLICATION_INPUT_V1.tar.gz",packet)},
                          {"name":"ROOT_APPLICATION_SCOPE_GO_V1.json","path":str(out/"ROOT_APPLICATION_SCOPE_GO_V1.json"),
                           "bytes":None,"sha256":None}]}
        doc(out/"PRIVATE_INPUT_MANIFEST_PENDING_V1.json",private)
        artifacts=[f"MEM_DIRECT_QUARTER_QUAL_RAW.part{i:03}" for i in range(8)]
        artifacts+=["MEM_DIRECT_QUARTER_QUAL_ARCHIVE.json","MEM_DIRECT_QUARTER_QUAL_RESULT.json","MEM_DIRECT_QUARTER_QUAL_TERMINAL.json"]
        argv=["plan","--provider","colab","--account","qiqian","--accelerator","cpu","--timeout","600","--json",
              "--request-id",REQUEST,"--source",str(out/"CLOUD_QUALIFICATION_V1.py"),"--private-input-manifest",
              str(out/"PRIVATE_INPUT_MANIFEST_V1.json"),"--colab-resource-profile","private-ml-cpu600-as16g-art96m-v1",
              "--colab-private-inputs-cpu600-v1"]
        for name in artifacts: argv+=["--artifact",name]
        plan={"schema":"hepta.mem.direct-quarter.bound-application-plan.v1",
              "status":"BOUND_METADATA_ONLY_PENDING_ROOT_GO_AND_NORMAL_PLAN","root_dispatch_only":True,
              "request_id":REQUEST,"known_source":pin(out/"CLOUD_QUALIFICATION_V1.py",bound_raw),
              "input_packet":pin(out/"APPLICATION_INPUT_V1.tar.gz",packet),
              "normal_plan_request":{"host":"rog","executable":"/home/qian-qi/.local/bin/hepta-compute","args":argv,
                  "cwd":str(out),"env":{},"idempotency_key":"cell-fcf2-mem-direct-quarter-qualification-normal-plan-v1",
                  "timeout_seconds":120,"memory_max_bytes":268435456,"cpu_quota_percent":100,"nice":15},
              "execute_argv_after_actual_root_GO":["execute","--request-id",REQUEST],
              "execute_must_wait_for_actual_normal_plan_digest":True,
              "resource_contract":{"provider_seconds":600,"wrapper_seconds":300,"parent_command_seconds":150,
                  "original_runner_seconds":120,"native_child_seconds":30,"artifact_checker_seconds":30,
                  "original_retained_bytes":8388608,"original_file_limit":450,"private_packet_max_bytes":4194304,
                  "private_total_max_bytes":8388608,"raw_archive_max_bytes":33554432,"archive_parts":8},
              "counts":{"native":33,"native_success":10,"native_refusal":23,"host_refusal":6,
                        "compiler":0,"Reader":0,"old_MEM":0,"old_trace":0,"model":0,"formal_data":0},
              "scope":"No SDK request dispatched by this freezer. Original runner invokes its checker once internally.",
              "private_manifest_note":"Root adds its actual GO FilePin/total; owning_task equals request_id."}
        doc(out/"EXECUTION_PLAN_V1.json",plan)
        doc(out/"APPLICATION_PACKET_MANIFEST_V1.json",
            {"schema":"hepta.mem.direct-quarter.packet-manifest.v1",
             "archive":pin(out/"APPLICATION_INPUT_V1.tar.gz",packet),"members":30,"expanded_bytes":expanded,
             "files":[{"path":name,"bytes":len(raw),"sha256":sha(raw)} for name,raw in sorted(members.items())]})
        bound_note = (
            "# Actual application binding V1\n\n"
            "This metadata stage changes only four constant groups in the preserved wrapper draft. "
            "The archived draft contract describes the earlier unbound state; this addendum fixes the actual "
            "BUILD/object/library/frame/admission and 30-member input packet. It grants no application execution.\n\n"
            f"Candidate source: {SOURCE_SHA}\n\nBuild: {BUILD_SHA}\n\nLibrary: 17256 bytes / {LIBRARY_SHA}\n\n"
            f"Object: 8016 bytes / {OBJECT_SHA}\n\nFrame: {FRAME_SHA}; native incremental stack 4496 bytes.\n\n"
            f"Root ELF admission: {ADMISSION_SHA}\n\nInput packet: {len(packet)} bytes / {sha(packet)}; "
            f"30 members / {expanded} uncompressed member bytes.\n\n"
            "The roster remains 33 native calls (10 successes, 23 Core refusals), plus 6 host refusals. "
            "Original native/checker/runner limits are 30/30/120 seconds and 8 MiB/450 files. "
            "Outer command/wrapper/provider limits are 150/300/600 seconds. "
            "The original runner invokes its retained checker exactly once. No old MEM/trace calls, "
            "Reader, Rust, model, training or formal data are included.\n\n"
            "The root must issue a fresh actual scope GO and complete the two-file private manifest, "
            "whose owning_task must equal request_id. Only actual cloud Python identity and the new task output "
            "path may be used in the reviewed child-GO derivation. Unknown execution remains unknown; "
            "provider/h terminal and release evidence are still required. No plan or allocation occurs here.\n")
        put(out/"BOUND_CONTRACT_V1.md",bound_note.encode())
        for name,raw in members.items():
            actual,_=read(out/"input"/name,2<<20,sha(raw),len(raw),remember=False)
            need(actual==raw,"on-disk packet readback")
        actual,_=read(out/"APPLICATION_INPUT_V1.tar.gz",4<<20,sha(packet),len(packet),remember=False)
        need(actual==packet,"on-disk archive readback")
        for path,(raw,identity) in list(ORIGINALS.items()):
            actual,current=read(Path(path),max(len(raw),1),sha(raw),len(raw),remember=False)
            need(actual==raw and current==identity,"original changed after metadata freeze")
        need(time.monotonic_ns()-started<60_000_000_000,"metadata 60 second bound")
        generated=[]
        for path in sorted(out.rglob("*")):
            need(not path.is_symlink(),"output symlink")
            if path.is_file():
                raw,_=read(path,4<<20,remember=False); generated.append(pin(path,raw))
        doc(out/"SOURCE_MANIFEST_V1.json",
            {"schema":"hepta.mem.direct-quarter.bound-wrapper-source.v1","status":"METADATA_FROZEN_NO_APPLICATION_GO",
             "source_files":generated,"scientific_source_manifest_sha256":SOURCE_SHA,
             "original_draft":pin(draft_path,draft_raw),"only_four_parameter_groups_changed":True})
        answer.update(status="PASS_METADATA_FROZEN",members=30,expanded_bytes=expanded,
                      packet=pin(out/"APPLICATION_INPUT_V1.tar.gz",packet),wrapper=pin(out/"CLOUD_QUALIFICATION_V1.py",bound_raw),
                      frame=pin(frame_path,frame_raw),admission=pin(admission_path,admission_raw),
                      actual_stack_bytes=4496,draft_preserved_sha256=DRAFT_SHA,scientific_sources_unchanged=23,
                      original_inputs_unchanged=len(ORIGINALS),generated_files_before_manifest=len(generated),
                      private_files_mode="0600",elapsed_ns_before_final_receipt=time.monotonic_ns()-started,
                      semantics="Metadata packaging and constant binding only; no application or cloud permission created.")
    except BaseException: answer["error"]=traceback.format_exc()
    doc(out/"FREEZE_RESULT_V1.json",answer); print(json.dumps(answer,sort_keys=True),flush=True)
    return 0 if answer["status"]=="PASS_METADATA_FROZEN" else 1
if __name__=="__main__": raise SystemExit(main())
