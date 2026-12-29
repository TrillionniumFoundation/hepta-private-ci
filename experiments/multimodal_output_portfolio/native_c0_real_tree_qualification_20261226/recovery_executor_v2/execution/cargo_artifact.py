"""Recover one already compiled Cargo artifact; generic file admission stays strict."""
import hashlib
import json
import os
from pathlib import Path
import stat
import traceback
from integration_io import read_bound, record, save, write

HERE=Path(__file__).resolve().parent
SOURCE_SHA="59a99523ad80dbe2b91271d73a80015d03085206b388800ed32bd77dc1d56551"
PRIOR_ROOT="/home/qian-qi/work/ndu-native-c0-real-tree-integration-29c21622-20261226-v1"
PRIOR_JOB="1a2b3966cc1-d253-32811"
PRODUCT=PRIOR_ROOT+"/first_qualification_q1.build_target/release/ndu-finite-law-numeric"
PRODUCT_SHA="45713b4fdfe2fdb8d786a70ab63fb60b18548be93d9fa88633789fcb79bb9972"
PRODUCT_BYTES=593656

def unpack(tool):
    if tool.get("isError"):raise ValueError("Prior normal tool error")
    if tool.get("structuredContent") is not None:return tool["structuredContent"]
    blocks=tool.get("content")
    if type(blocks) is not list or len(blocks)!=1 or blocks[0].get("type")!="text":
        raise ValueError("Prior complete normal tool return")
    return json.loads(blocks[0]["text"])

def stat_words(st):
    return {"device":st.st_dev,"inode":st.st_ino,"mode":stat.S_IMODE(st.st_mode),
            "file_type":stat.S_IFMT(st.st_mode),"link_count":st.st_nlink,
            "uid":st.st_uid,"gid":st.st_gid,"bytes":st.st_size,
            "mtime_ns":str(st.st_mtime_ns),"ctime_ns":str(st.st_ctime_ns)}

def admit_prior(output,source_rows,source_sha):
    binding=json.loads((HERE/"PRIOR_COMPILE_BINDING.json").read_bytes())
    if (binding["schema"]!="ndu.native-c0.cargo-artifact-recovery.v2"
        or binding["prior_root"]!=PRIOR_ROOT or binding["prior_job_id"]!=PRIOR_JOB
        or binding["prior_source_manifest_sha256"]!=SOURCE_SHA or source_sha!=SOURCE_SHA):
        raise ValueError("Exact prior compile/source binding required")
    raw={}
    for name,wanted in binding["files"].items():
        relative=Path(name)
        if relative.is_absolute() or ".." in relative.parts or relative.as_posix()!=name:
            raise ValueError("Prior original relative name")
        value=read_bound(Path(PRIOR_ROOT)/relative,wanted,cap=1<<20)
        write(output/"prior_first_run"/relative,value)
        raw[name]=value
    first="first_qualification_q1/"
    execution=json.loads(raw[first+"EXECUTION.json"])
    receipt=json.loads(raw["first_qualification_q1.RECEIPT.json"])
    request=json.loads(raw[first+"COMPILE_REQUEST.json"])
    returned=json.loads(raw[first+"COMPILE_RETURN.json"])
    archive=json.loads(raw[first+"FILE_MANIFEST.json"])["files"]
    controls=json.loads(raw["FIRST_QUALIFICATION_NORMAL_CONTROLS.original.json"])
    terminal=unpack(controls["terminal"]);logs=unpack(controls["logs"])
    expected_command=binding["prior_actual_compile_argv"]
    if (execution["status"]!="FAILED" or execution["finalization_errors"]!=[]
        or receipt["status"]!="FAILED" or receipt["finalization_errors"]!=[]
        or "SCIENCE" in execution["returns"] or "SCIENCE_REQUEST.json" in archive
        or any(name.startswith("science/") for name in archive)):
        raise ValueError("Prior failure must precede scientific child")
    if (request["argv"]!=expected_command or returned["argv"]!=expected_command
        or request["cwd"]!=PRIOR_ROOT+"/first_qualification_q1/build_source"
        or request["environment"]["CARGO_TARGET_DIR"]!=PRIOR_ROOT+"/first_qualification_q1.build_target"
        or returned["actual_exit_code"]!=0 or returned["timed_out"] is not False
        or returned["error"] is not None or execution["returns"]["COMPILE"]!=returned):
        raise ValueError("Actual original offline compile must have succeeded")
    for stream in ("stdout","stderr"):
        value=raw[first+"COMPILE."+stream]
        if {"bytes":len(value),"sha256":hashlib.sha256(value).hexdigest()}!=returned[stream]:
            raise ValueError("Complete original compile stream mismatch")
    if (terminal["job_id"]!=PRIOR_JOB or terminal["exit_code"]!=1
        or terminal["state"]!="failed" or terminal["timed_out"] is not False
        or terminal["output_complete"] is not True or terminal["output_durable"] is not True
        or terminal["terminal_publication_confirmed"] is not True):
        raise ValueError("Prior authoritative complete failed terminal")
    for stream in ("stdout","stderr"):
        actual=logs[stream];data=bytes.fromhex(actual["bytes_hex"])
        if (actual["offset"]!=0 or actual["eof"] is not True
            or actual["next_offset"]!=len(data) or actual["size"]!=len(data)
            or terminal["log_bytes"][stream]!={"seen":len(data),"stored":len(data)}
            or terminal["log_errors"][stream] is not None
            or terminal["log_synced"][stream] is not True
            or terminal["log_truncated"][stream] is not False):
            raise ValueError("Prior complete durable stream identity")
    if logs["job_id"]!=PRIOR_JOB:raise ValueError("Original normal log job mismatch")
    prior_request=json.loads(raw["FIRST_QUALIFICATION_REQUEST.original.json"])
    prior_start=unpack(json.loads(raw["FIRST_QUALIFICATION_START.original.json"]))
    if (prior_start["job"]["id"]!=PRIOR_JOB
        or prior_start["job"]["args"]!=prior_request["args"]
        or prior_start["job"]["idempotency_key"]!=prior_request["idempotency_key"]
        or prior_start["job"]["executable"]!=prior_request["executable"]
        or prior_start["job"]["host"]!="rog"
        or prior_start["launch"]["ok"] is not True
        or prior_request!=controls["request"]):
        raise ValueError("Original normal request/start chain mismatch")
    if (receipt["commit"]!=binding["prior_commit"]
        or receipt["source_manifest_sha256"]!=source_sha
        or receipt["executor_manifest_sha256"]!=binding["prior_executor_manifest_sha256"]):
        raise ValueError("Original source/executor commit binding")
    prior_pub=json.loads(raw["ROOT_ACTUAL_PUBLICATION.json"])
    if (prior_pub["commit"]!=binding["prior_commit"]
        or prior_pub["source_manifest_sha256"]!=source_sha
        or prior_pub["source_full_readback_passed"] is not True):
        raise ValueError("Original root publication binding")
    for name,wanted in source_rows.items():
        if archive.get("source/"+name)!=wanted:
            raise ValueError("Current science differs from original source snapshot")
        if name.startswith("build_seed/"):
            if archive.get("build_source/"+name[len("build_seed/"):])!=wanted:
                raise ValueError("Recovered binary compile source differs")
    if json.loads(raw[first+"SOURCE_AFTER.json"])!={"files":source_rows,"unchanged":True}:
        raise ValueError("Original science source-after identity")
    result={"prior_job":PRIOR_JOB,"prior_commit":binding["prior_commit"],
            "prior_outer_status":"FAILED","compile_actual_exit_code":0,
            "new_compile_runs":0,"prior_science_spawn":0,"old_test_runs":0,
            "original_source_members":len(source_rows),
            "compile_argv":expected_command,"compile_return":returned,
            "prior_archive":receipt["archive"],
            "normal_authentication_scope":"Root separately verified original normal job; this code verifies its exact frozen originals and internal consistency."}
    save(output/"PRIOR_COMPILE_ADMISSION.json",result)
    return binding,result

def copy_one_cargo_product(output,binding):
    wanted=binding["cargo_product"]
    if (wanted["path"]!=PRODUCT or wanted["sha256"]!=PRODUCT_SHA
        or wanted["bytes"]!=PRODUCT_BYTES or wanted["link_count"]!=2):
        raise ValueError("Only this exact trusted Cargo hardlink is admitted")
    source=Path(PRODUCT)
    if not source.is_absolute() or any(p.is_symlink() for p in (source,*source.parents)):
        raise ValueError("No symbolic link in known Cargo artifact path")
    save(output/"CARGO_PRODUCT_REQUEST.json",{"expected":wanted,"max_read_bytes":PRODUCT_BYTES+1,
        "new_compile_runs":0,"generic_single_link_record_unchanged":True})
    fd=None;before=None;after=None;raw=bytearray();failure=None
    try:
        fd=os.open(source,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
        initial=os.fstat(fd);before=stat_words(initial)
        if not stat.S_ISREG(initial.st_mode):
            raise ValueError("Cargo artifact is not a regular descriptor")
        for key in ("device","inode","mode","link_count","uid","gid","bytes","mtime_ns","ctime_ns"):
            if before[key]!=wanted[key]:raise ValueError("Cargo descriptor identity differs: "+key)
        while len(raw)<PRODUCT_BYTES+1:
            chunk=os.read(fd,min(65536,PRODUCT_BYTES+1-len(raw)))
            if not chunk:break
            raw.extend(chunk)
        after=stat_words(os.fstat(fd))
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    finally:
        if fd is not None:
            try:os.close(fd)
            except BaseException as error:
                if failure is None:failure={"type":type(error).__name__,"message":str(error)}
    value=bytes(raw)
    write(output/"CARGO_PRODUCT_READ.original.bin",value)
    actual={"bytes":len(value),"sha256":hashlib.sha256(value).hexdigest()}
    save(output/"CARGO_PRODUCT_RETURN_BEFORE_ASSERT.json",{"before":before,"after":after,
        "actual":actual,"error":failure,"prefix_saved":True,"executed":False})
    if failure is not None:raise RuntimeError("Known Cargo artifact read failed: "+failure["message"])
    if before!=after:raise ValueError("Known Cargo artifact changed during descriptor read")
    if actual!={"bytes":PRODUCT_BYTES,"sha256":PRODUCT_SHA}:
        raise ValueError("Known Cargo artifact full byte identity differs")
    binary=output/"ndu-finite-law-numeric"
    write(binary,value)
    binary.chmod(0o700)
    if record(binary.resolve(),cap=16<<20)!=actual:
        raise ValueError("Create-only single-link executable copy differs")
    save(output/"CARGO_PRODUCT_COPY.json",{"source":PRODUCT,"source_link_count":before["link_count"],
        "destination":str(binary),"destination_link_count":binary.stat().st_nlink,
        "identity":actual,"complete_copy_readback":True,"new_compile_runs":0})
    return binary,actual
