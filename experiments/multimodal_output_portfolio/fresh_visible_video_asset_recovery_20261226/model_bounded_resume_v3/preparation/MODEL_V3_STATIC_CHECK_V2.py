import ast
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import time
import traceback
import zipfile

PACKET=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2/MODEL_V3_SOURCE_PACKET.original.json")
PACKET_SHA="a72155675345b077a97c91244fd6d44f73d20cd262233933cbe7d133d4188c91"
PACKET_BYTES=286538
MF_SHA="33aaa27262e62b103d2034b46c8824c2f401c9e5dd7e8466d2ef54b507206e8c"
CANDIDATE=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v3")
WORK=CANDIDATE/"static_check_v2"
REQUEST=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2/MODEL_V3_STATIC_CHECK_V2_REQUEST.original.json")

def encoded(v):return (json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+"\n").encode()
def desc(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def stable(path,cap=2*1024*1024):
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError("No input symlinks")
    with path.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_nlink!=1 or not 0<=a.st_size<=cap:raise ValueError("Bounded regular original")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    token=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if token(a)!=token(b) or len(raw)!=a.st_size:raise ValueError("Changing input")
    return raw
def write(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    if any(p.is_symlink() for p in (path,*path.parents)):raise ValueError("No output symlinks")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view)
            if not 0<n<=len(view):raise OSError("Nonprogressing write")
            view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    if stable(path,max(len(raw),1))!=raw:raise OSError("Original write/readback differs")
    return desc(raw)

started=time.monotonic()
job=os.environ.get("HEPTA_RUNTIME_JOB_ID")
primary=None
errors=[]
answer=None
archive_identity=None
created=False
try:
    if not isinstance(job,str) or not job:raise ValueError("Normal job identity")
    if not sys.flags.isolated or not sys.flags.no_site or not sys.dont_write_bytecode:raise ValueError("Fixed isolated no-site entry")
    if [k for k in os.environ if k.startswith("HEPTA_") and k!="HEPTA_RUNTIME_JOB_ID"]:raise ValueError("Other runtime identity variable")
    os.umask(0o077)
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]})
    if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    wanted={"CPU":(30,35),"AS":(512*1024**2,)*2,"FSIZE":(16*1024**2,)*2,"NOFILE":(64,64),"CORE":(0,0)}
    actual={}
    for name,value in wanted.items():
        resource.setrlimit(getattr(resource,"RLIMIT_"+name),value)
        actual[name]=list(resource.getrlimit(getattr(resource,"RLIMIT_"+name)))
        if actual[name]!=list(value):raise ValueError("Actual static rlimit differs")
    raw=stable(PACKET)
    if desc(raw)!={"bytes":PACKET_BYTES,"sha256":PACKET_SHA}:raise ValueError("Frozen complete packet differs")
    packet=json.loads(raw)
    if packet["workspace"]!=str(CANDIDATE) or packet["source_root"]!=str(CANDIDATE/"source"):raise ValueError("Fixed new workspace")
    WORK.mkdir(mode=0o700,parents=False,exist_ok=False);created=True
    source=CANDIDATE/"source"
    if not source.is_dir():raise ValueError("Original materialized source is missing")
    write(WORK/"SOURCE_PACKET.original.json",raw)
    write(WORK/"STATIC_REQUEST.original.json",stable(REQUEST,65536))
    write(WORK/"STATIC_MATERIALIZER.original.py",stable(Path(__file__).resolve(),65536))
    write(WORK/"FIRST_STATIC_FAILURE.original.json","{\n  \"schema\": \"hepta.model-bounded-resume.static-first-failure-handoff.v1\",\n  \"first_request_original\": \"{\\n  \\\"host\\\": \\\"desktop\\\",\\n  \\\"executable\\\": \\\"/usr/bin/python3.12\\\",\\n  \\\"args\\\": [\\n    \\\"-I\\\",\\n    \\\"-S\\\",\\n    \\\"-B\\\",\\n    \\\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2/MODEL_V3_STATIC_MATERIALIZER.py\\\"\\n  ],\\n  \\\"cwd\\\": \\\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2\\\",\\n  \\\"idempotency_key\\\": \\\"ndu-embeddinggemma2-bounded-model-static-first-29c21622-20261226-v3\\\",\\n  \\\"timeout_seconds\\\": 60,\\n  \\\"cpu_quota_percent\\\": 100,\\n  \\\"memory_max_bytes\\\": 536870912,\\n  \\\"nice\\\": 15\\n}\\n\",\n  \"first_start_original\": \"{\\n  \\\"audit_recorded\\\": true,\\n  \\\"job\\\": {\\n    \\\"args\\\": [\\n      \\\"-I\\\",\\n      \\\"-S\\\",\\n      \\\"-B\\\",\\n      \\\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2/MODEL_V3_STATIC_MATERIALIZER.py\\\"\\n    ],\\n    \\\"created_unix_ms\\\": 1798311178022,\\n    \\\"cwd\\\": \\\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2\\\",\\n    \\\"env_keys\\\": [],\\n    \\\"executable\\\": \\\"/usr/bin/python3.12\\\",\\n    \\\"execution_mode\\\": \\\"operator\\\",\\n    \\\"host\\\": \\\"desktop\\\",\\n    \\\"id\\\": \\\"1a2b3b2ef26-d253-32d4d\\\",\\n    \\\"idempotency_key\\\": \\\"ndu-embeddinggemma2-bounded-model-static-first-29c21622-20261226-v3\\\",\\n    \\\"launch_error\\\": null,\\n    \\\"launch_state\\\": \\\"launched\\\",\\n    \\\"remote_job_dir\\\": \\\"/home/qian-qi/.local/state/hepta-runtime-mac-worker/jobs/1a2b3b2ef26-d253-32d4d\\\",\\n    \\\"request_digest\\\": \\\"295def3b0682ecf90e79430ca0811014c553668ed9bc8c35723310c510bff07a\\\",\\n    \\\"request_fingerprint\\\": 2980801565180488953,\\n    \\\"ssh_target\\\": \\\"desktop-ts\\\",\\n    \\\"system_jobctl\\\": false,\\n    \\\"unit\\\": \\\"hepta-runtime-job-1a2b3b2ef26-d253-32d4d\\\"\\n  },\\n  \\\"launch\\\": {\\n    \\\"backend\\\": \\\"systemd\\\",\\n    \\\"launcher_pid\\\": null,\\n    \\\"ok\\\": true,\\n    \\\"unit\\\": \\\"hepta-runtime-job-1a2b3b2ef26-d253-32d4d\\\"\\n  },\\n  \\\"local_record_pending\\\": false,\\n  \\\"reused\\\": false\\n}\",\n  \"first_status_original\": \"{\\n  \\\"at_unix_ms\\\": 1798311188251,\\n  \\\"audit_recorded\\\": true,\\n  \\\"automatic_retry\\\": false,\\n  \\\"cancelled\\\": false,\\n  \\\"exit_code\\\": 1,\\n  \\\"job_id\\\": \\\"1a2b3b2ef26-d253-32d4d\\\",\\n  \\\"launch_nonce\\\": \\\"b54a0d6bf8173162dcf1e766a07c009a\\\",\\n  \\\"log_bytes\\\": {\\n    \\\"stderr\\\": {\\n      \\\"seen\\\": 0,\\n      \\\"stored\\\": 0\\n    },\\n    \\\"stdout\\\": {\\n      \\\"seen\\\": 1166,\\n      \\\"stored\\\": 1166\\n    }\\n  },\\n  \\\"log_errors\\\": {\\n    \\\"stderr\\\": null,\\n    \\\"stdout\\\": null\\n  },\\n  \\\"log_synced\\\": {\\n    \\\"stderr\\\": true,\\n    \\\"stdout\\\": true\\n  },\\n  \\\"log_truncated\\\": {\\n    \\\"stderr\\\": false,\\n    \\\"stdout\\\": false\\n  },\\n  \\\"output_complete\\\": true,\\n  \\\"output_durable\\\": true,\\n  \\\"state\\\": \\\"failed\\\",\\n  \\\"terminal_publication_confirmed\\\": true,\\n  \\\"terminal_publication_protocol\\\": 1,\\n  \\\"timed_out\\\": false\\n}\",\n  \"first_logs_original\": \"{\\n  \\\"audit_recorded\\\": true,\\n  \\\"job_id\\\": \\\"1a2b3b2ef26-d253-32d4d\\\",\\n  \\\"stderr\\\": {\\n    \\\"bytes_hex\\\": \\\"\\\",\\n    \\\"eof\\\": true,\\n    \\\"next_offset\\\": 0,\\n    \\\"offset\\\": 0,\\n    \\\"size\\\": 0,\\n    \\\"text\\\": \\\"\\\"\\n  },\\n  \\\"stdout\\\": {\\n    \\\"bytes_hex\\\": \\\"7b2261726368697665223a207b22616c6c5f5348415f4352435f454f46223a20747275652c20226279746573223a203133343339302c20226d656d62657273223a2032312c202270617468223a20222f686f6d652f7169616e2d71692f486570746152756e74696d655461736b732f6e64752d656d62656464696e6767656d6d61322d626f756e6465642d6d6f64656c2d726573756d652d32303236313232362d76332e7374617469632e6f726967696e616c2e7a6970222c2022736861323536223a202265373130383136633335373734376539653239613235346366623531313639383262336532663862396335373464646163346364393261613131386266333430227d2c202263616e6469646174655f696d706f727473223a20302c20226572726f72223a207b226d657373616765223a2022276469637427206f626a65637420686173206e6f206174747269627574652027656e636f646527222c202274726163656261636b223a202254726163656261636b20286d6f737420726563656e742063616c6c206c617374293a5c6e202046696c65205c222f686f6d652f7169616e2d71692f486570746152756e74696d655461736b732f6e64752d656d62656464696e6767656d6d61322d626f756e6465642d6d6f64656c2d726573756d652d32303236313232362d76322f4d4f44454c5f56335f5354415449435f4d4154455249414c495a45522e70795c222c206c696e65203132372c20696e203c6d6f64756c653e5c6e20202020777269746528574f524b2f5c224d494e494d414c5f56332e70617463685c222c7061636b65745b5c22736f757263655f64656c74615c225d5b5c2270617463685c225d2e656e636f6465285c22757466385c2229295c6e202020202020202020202020202020202020202020202020202020202020202020205e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5e5c6e4174747269627574654572726f723a20276469637427206f626a65637420686173206e6f206174747269627574652027656e636f6465275c6e222c202274797065223a20224174747269627574654572726f72227d2c202266696e616c697a6174696f6e5f6572726f7273223a205b5d2c20226d6f64656c5f666f727761726473223a20302c20226e6574776f726b5f63616c6c73223a20302c20226e6f726d616c5f6a6f62223a202231613262336232656632362d643235332d3332643464222c2022707269766174655f7461726765745f7265616473223a20302c2022736f757263655f6d616e69666573745f736861323536223a202233336161613237323632653632623130336432303334623436633838323463326634303163396535646437653834363664326566353462353037323036653863222c2022736f757263655f726f6f74223a20222f686f6d652f7169616e2d71692f486570746152756e74696d655461736b732f6e64752d656d62656464696e6767656d6d61322d626f756e6465642d6d6f64656c2d726573756d652d32303236313232362d76332f736f75726365222c2022737461747573223a20224641494c4544227d0a\\\",\\n    \\\"eof\\\": true,\\n    \\\"next_offset\\\": 1166,\\n    \\\"offset\\\": 0,\\n    \\\"size\\\": 1166,\\n    \\\"text\\\": \\\"{\\\\\\\"archive\\\\\\\": {\\\\\\\"all_SHA_CRC_EOF\\\\\\\": true, \\\\\\\"bytes\\\\\\\": 134390, \\\\\\\"members\\\\\\\": 21, \\\\\\\"path\\\\\\\": \\\\\\\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v3.static.original.zip\\\\\\\", \\\\\\\"sha256\\\\\\\": \\\\\\\"e710816c357747e9e29a254cfb5116982b3e2f8b9c574ddac4cd92aa118bf340\\\\\\\"}, \\\\\\\"candidate_imports\\\\\\\": 0, \\\\\\\"error\\\\\\\": {\\\\\\\"message\\\\\\\": \\\\\\\"'dict' object has no attribute 'encode'\\\\\\\", \\\\\\\"traceback\\\\\\\": \\\\\\\"Traceback (most recent call last):\\\\\\\\n  File \\\\\\\\\\\\\\\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2/MODEL_V3_STATIC_MATERIALIZER.py\\\\\\\\\\\\\\\", line 127, in <module>\\\\\\\\n    write(WORK/\\\\\\\\\\\\\\\"MINIMAL_V3.patch\\\\\\\\\\\\\\\",packet[\\\\\\\\\\\\\\\"source_delta\\\\\\\\\\\\\\\"][\\\\\\\\\\\\\\\"patch\\\\\\\\\\\\\\\"].encode(\\\\\\\\\\\\\\\"utf8\\\\\\\\\\\\\\\"))\\\\\\\\n                                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\\\\\\\\nAttributeError: 'dict' object has no attribute 'encode'\\\\\\\\n\\\\\\\", \\\\\\\"type\\\\\\\": \\\\\\\"AttributeError\\\\\\\"}, \\\\\\\"finalization_errors\\\\\\\": [], \\\\\\\"model_forwards\\\\\\\": 0, \\\\\\\"network_calls\\\\\\\": 0, \\\\\\\"normal_job\\\\\\\": \\\\\\\"1a2b3b2ef26-d253-32d4d\\\\\\\", \\\\\\\"private_target_reads\\\\\\\": 0, \\\\\\\"source_manifest_sha256\\\\\\\": \\\\\\\"33aaa27262e62b103d2034b46c8824c2f401c9e5dd7e8466d2ef54b507206e8c\\\\\\\", \\\\\\\"source_root\\\\\\\": \\\\\\\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v3/source\\\\\\\", \\\\\\\"status\\\\\\\": \\\\\\\"FAILED\\\\\\\"}\\\\n\\\"\\n  }\\n}\",\n  \"archive\": {\n    \"all_SHA_CRC_EOF\": true,\n    \"bytes\": 134390,\n    \"members\": 21,\n    \"path\": \"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v3.static.original.zip\",\n    \"sha256\": \"e710816c357747e9e29a254cfb5116982b3e2f8b9c574ddac4cd92aa118bf340\"\n  },\n  \"error\": {\n    \"message\": \"'dict' object has no attribute 'encode'\",\n    \"traceback\": \"Traceback (most recent call last):\\n  File \\\"/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-bounded-model-resume-20261226-v2/MODEL_V3_STATIC_MATERIALIZER.py\\\", line 127, in <module>\\n    write(WORK/\\\"MINIMAL_V3.patch\\\",packet[\\\"source_delta\\\"][\\\"patch\\\"].encode(\\\"utf8\\\"))\\n                                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\\nAttributeError: 'dict' object has no attribute 'encode'\\n\",\n    \"type\": \"AttributeError\"\n  },\n  \"source_unchanged\": true,\n  \"candidate_imports\": 0,\n  \"GETs\": 0,\n  \"correction\": \"Static wrapper only: extract patch.text with its bytes/SHA; read original candidate source, output fresh static_check_v2. No candidate source edit.\"\n}\n".encode("utf8"))
    write(WORK/"STATIC_ADMISSION.json",encoded({
        "job_before":job,"actual_python":sys.executable,"python_version":platform.python_version(),
        "python_identity":desc(stable(Path(sys.executable).resolve(),32*1024**2)),
        "affinity":sorted(os.sched_getaffinity(0)),"nice":os.getpriority(os.PRIO_PROCESS,0),
        "requested_rlimits":{k:list(v) for k,v in wanted.items()},"actual_rlimits":actual,
        "candidate_imports":0,"network_calls":0,"model_forwards":0,"private_target_reads":0}))
    files=packet["files"]
    if len(files)!=13:raise ValueError("Exact 13 source files")
    mfraw=files["SOURCE_MANIFEST.json"].encode("utf8")
    if hashlib.sha256(mfraw).hexdigest()!=MF_SHA:raise ValueError("Exact source manifest")
    mf=json.loads(mfraw)
    expected={v["path"]:{k:v[k] for k in ("bytes","sha256")} for v in mf["members"]}
    if len(expected)!=12 or set(files)!=set(expected)|{"SOURCE_MANIFEST.json"}:raise ValueError("Complete source membership")
    expected["SOURCE_MANIFEST.json"]=desc(mfraw)
    identities={}
    for name,text in files.items():
        if "/" in name or name in ("",".","..") or type(text) is not str:raise ValueError("Flat source text only")
        body=text.encode("utf8")
        if desc(body)!=expected[name]:raise ValueError("Source member differs")
        if stable(source/name)!=body:raise ValueError("Existing original candidate source differs")
        identities[name]=desc(body)
        write(WORK/"source_snapshot"/name,body)
    write(WORK/"SOURCE_IDENTITIES.before.json",encoded(identities))
    oldroot=Path(packet["original_failed_source"]["workspace"])/"source"
    oldmfraw=stable(oldroot/"SOURCE_MANIFEST.json")
    if hashlib.sha256(oldmfraw).hexdigest()!=packet["original_failed_source"]["source_manifest_sha256"]:raise ValueError("Original source manifest differs")
    oldmf=json.loads(oldmfraw)
    oldpins={v["path"]:{k:v[k] for k in ("bytes","sha256")} for v in oldmf["members"]}
    oldpins["SOURCE_MANIFEST.json"]=desc(oldmfraw)
    old={}
    for name,pin in oldpins.items():
        body=stable(oldroot/name)
        if desc(body)!=pin:raise ValueError("Original failed source differs")
        old[name]=body.decode("utf8")
    if {x.name for x in oldroot.iterdir()}!=set(old):raise ValueError("Original flat source closure")
    changed=[]
    unchanged=[]
    for name in sorted(set(old)|set(files)):
        a=old.get(name)
        b=files.get(name)
        if a==b:
            unchanged.append({"path":name,**desc(b.encode("utf8"))})
        else:
            changed.append({"path":name,"old":None if a is None else desc(a.encode("utf8")),
                            "current":None if b is None else desc(b.encode("utf8"))})
    if changed!=packet["source_delta"]["changed"] or unchanged!=packet["source_delta"]["unchanged"]:raise ValueError("Exact original-to-v3 difference table")
    newplan=json.loads(files["PLAN_FIXED.json"])
    oldplan=json.loads(old["PLAN_FIXED.json"])
    if json.loads(files["MODEL_API.original.json"])!=json.loads(old["MODEL_API.original.json"]):raise ValueError("Original fifteen assets changed")
    for field in ("work_seconds","operator_seconds","cpu_seconds","memory_bytes","file_size_bytes","output_cap_bytes","control_cap_bytes","returned_metadata_reserve_bytes","public_archive_cap_bytes","free_bytes","open_files","cpu_count","nice"):
        if newplan["resources"][field]!=oldplan["resources"][field]:raise ValueError("Unchanged resource limit")
    for field in ("allowed_hosts","max_connections","max_redirects_per_open","window_bytes","read_bytes","socket_seconds","max_attempts_per_window","max_transient_retry_decisions","backoff_seconds"):
        if newplan["network"][field]!=oldplan["network"][field]:raise ValueError("Unchanged network retry/identity bound")
    patch=packet["source_delta"]["patch"]
    patch_raw=patch["text"].encode("utf8")
    if desc(patch_raw)!={k:patch[k] for k in ("bytes","sha256")}:raise ValueError("Complete exact patch identity")
    write(WORK/"MINIMAL_V3.patch",patch_raw)
    write(WORK/"STATIC_SOURCE_DELTA.json",encoded({"changed":changed,"unchanged":unchanged,
        "all_prior_source_bytes_verified":True,"candidate_imports":0,
        "old_model_payloads_opened":0,"network_calls":0}))
    write(WORK/"SAVED_METADATA_ACCOUNTING.json","{\n  \"schema\": \"hepta.model-bounded-resume.saved-metadata-accounting.v1\",\n  \"scope\": \"Cached original manifest metadata only; no new body read, imports, DNS or GET\",\n  \"manifest\": {\n    \"bytes\": 687768,\n    \"sha256\": \"09260c3c7f4c33f1db96bb84c497a509f658e2c06cda5c9897b8a8efd8690957\"\n  },\n  \"original_complete_windows\": 385,\n  \"original_raw_parts\": 398,\n  \"original_raw_bytes\": 808976384,\n  \"complete_window_bytes\": 807403520,\n  \"strict_partials\": [\n    1310720,\n    262144\n  ],\n  \"new_model_bytes\": 202701382,\n  \"new_other_bytes\": 36864581,\n  \"new_total_bytes\": 239565963,\n  \"passed\": true\n}\n".encode("utf8"))
    parsed=[]
    for name in sorted(files):
        if name.endswith(".py"):
            text=files[name]
            tree=ast.parse(text,filename=str(source/name),mode="exec")
            compile(tree,str(source/name),"exec",dont_inherit=True)
            parsed.append({"path":name,"bytes":expected[name]["bytes"],"sha256":expected[name]["sha256"],
                           "ast":True,"compile_only":True,"executed":False})
    if len(parsed)!=7:raise ValueError("Exactly 7 Python AST/compile checks")
    after={name:desc(stable(source/name)) for name in files}
    if after!=identities or {p.name for p in source.iterdir()}!=set(files):raise ValueError("Source after differs")
    if stable(PACKET)!=raw or os.environ.get("HEPTA_RUNTIME_JOB_ID")!=job:raise ValueError("Packet or normal identity changed")
    write(WORK/"SOURCE_IDENTITIES.after.json",encoded(after))
    answer={"schema":"hepta.model-bounded-resume.static-preparation.v3","status":"PASSED",
        "source_manifest_sha256":MF_SHA,"packet":desc(raw),"source_root":str(source),
        "files":after,"python_ast_compile_only":parsed,"candidate_imports":0,
        "network_calls":0,"model_forwards":0,"private_target_reads":0,
        "old_failed_job_not_relabelled":True,"pure_cases_executed":0,"prior_model_parts_opened":0}
    write(WORK/"STATIC_RESULT.json",encoded(answer))
except BaseException as exc:
    primary={"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    if created:
        try:write(WORK/"STATIC_FAILURE.json",encoded(primary))
        except BaseException as e:errors.append({"stage":"failure","error":repr(e)})
finally:
    if created:
        try:write(WORK/"STATIC_PROCESS.json",encoded({
            "status":"PASSED" if primary is None and not errors else "FAILED","error":primary,
            "finalization_errors":errors,"job_before":job,"job_after":os.environ.get("HEPTA_RUNTIME_JOB_ID"),
            "wall_seconds":time.monotonic()-started,"candidate_imports":0,
            "network_calls":0,"model_forwards":0,"private_target_reads":0}))
        except BaseException as e:errors.append({"stage":"process","error":repr(e)})
        try:
            members={}
            for p in sorted(WORK.rglob("*")):
                if p.is_symlink():raise ValueError("Unexpected static symlink")
                if p.is_file():members[p.relative_to(WORK).as_posix()]=desc(stable(p))
            mf=encoded({"members":members,"original_error":primary,"finalization_errors":errors})
            members["STATIC_FILE_MANIFEST.json"]=write(WORK/"STATIC_FILE_MANIFEST.json",mf)
            archive=WORK.with_suffix(".static.original.zip")
            with archive.open("xb") as handle:
                with zipfile.ZipFile(handle,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                    for name in sorted(members):z.writestr(name,stable(WORK/name))
                handle.flush();os.fsync(handle.fileno())
            with zipfile.ZipFile(archive) as z:
                if len(z.namelist())!=len(members) or set(z.namelist())!=set(members):raise ValueError("Complete static archive")
                for name,pin in members.items():
                    if desc(z.read(name))!=pin:raise ValueError("Static archive SHA/CRC/EOF")
            archive_identity={"path":str(archive),**desc(stable(archive,16*1024**2)),"members":len(members),"all_SHA_CRC_EOF":True}
        except BaseException as e:errors.append({"stage":"archive","error":repr(e)})
    result={"status":"PASSED" if primary is None and not errors and answer is not None else "FAILED",
        "source_root":str(CANDIDATE/"source"),"source_manifest_sha256":MF_SHA,"normal_job":job,
        "archive":archive_identity,"error":primary,"finalization_errors":errors,
        "candidate_imports":0,"network_calls":0,"model_forwards":0,"private_target_reads":0}
    if created:
        try:write(WORK/"STATIC_RECEIPT.json",encoded(result))
        except BaseException as e:errors.append({"stage":"receipt","error":repr(e)});result["status"]="FAILED"
    print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
sys.exit(0 if result["status"]=="PASSED" else 1)
