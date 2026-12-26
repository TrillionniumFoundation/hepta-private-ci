"""Preserve application originals and check receipt linkage. No candidate or ELF execution."""
import argparse, ast, gzip, hashlib, io, json, os, stat, tarfile, time, traceback
from pathlib import Path, PurePosixPath
REQUEST="cell-fcf2-mem-direct-quarter-qualification-v2"
DIGEST="9f258f2f7193d3503ed63060341f1ee811f804e94b8eca5bcae7e12f4d0ff8b8"
SOURCE_SHA="25326d9b008939fc615848ed321fe169b742fe6d87c823da6bd82beda255c51e"
WRAPPER_SHA="53341593ba7066fc67518d1a657b96344c7fc0c0cd1cc02c75b8dd9180d1f934"
BUILD_SHA="6d648b23bfa7a50c6e126fac4265ae47a066501a1d26fe8e9380934694f79509"
OBJECT_SHA="d4d54fbfc7dffae146e0f5f375c52260ea0044fe58b27c8141e81f4223fb1b11"
FRAME_SHA="fe01ddf650d2fbb5591a0b2d7c5b09646fc4df6e20e4539af614d53dcdbc44c8"
ADMISSION_SHA="75282a3d0d66d4466a6a1c3103b5901e2ed2b17c9899f8304ef3c281434eff76"
LIBRARY_SHA="aeeeaf8824a93a13626c59d3bc26d91c7485c9111919a6049e0f19c052830571"
PACKET_SHA="debe8ef0f30933b8d8f4afd2a911a1a192ab8989dbeed3ff0486b61c50ef590a"
PREFIX="MEM_DIRECT_QUARTER_QUAL"
PARTS=[f"{PREFIX}_RAW.part{i:03}" for i in range(8)]
NAMES=set(PARTS)|{f"{PREFIX}_{x}.json" for x in ("ARCHIVE","RESULT","TERMINAL")}|{"hepta-input-attestation.json","hepta-process-resources.json"}
FIELDS=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
def need(ok,why):
    if not ok: raise ValueError(why)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def parse(raw):
    def pairs(items):
        obj={}
        for key,value in items:
            need(key not in obj,"duplicate JSON key"); obj[key]=value
        return obj
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:need(False,"nonfinite JSON"))
def safe(path):
    need(path.is_absolute() and ".." not in path.parts,"absolute normalized path")
    need(all(not p.is_symlink() for p in (path,*path.parents)),"symlink path")
def read_pin(pin,maximum):
    path=Path(pin["path"]); safe(path)
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as stream:
        before=os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and type(pin["bytes"]) is int
             and 0<=pin["bytes"]<=maximum and before.st_size==pin["bytes"],"bounded regular original")
        raw=stream.read(maximum+1); after=os.fstat(stream.fileno())
    current=path.lstat(); identity=tuple(getattr(before,k) for k in FIELDS)
    need(identity==tuple(getattr(after,k) for k in FIELDS)==tuple(getattr(current,k) for k in FIELDS)
         and len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"original changed or pin mismatch")
    return raw,identity
def put(path,raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True); safe(path)
    with path.open("xb") as f: f.write(raw); f.flush(); os.fsync(f.fileno())
def doc(path,obj): put(path,(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode())
def relative(name):
    need(type(name) is str and name and "\\" not in name and "\0" not in name,"member name")
    p=PurePosixPath(name)
    need(not p.is_absolute() and name==p.as_posix()
         and all(x not in ("",".","..","__pycache__") for x in p.parts) and p.suffix!=".pyc","safe member")
    return p
def pin(path,raw): return {"path":str(path),"bytes":len(raw),"sha256":sha(raw)}
FLAG_NAMES=("isolated","ignore_environment","no_user_site","no_site",
            "dont_write_bytecode","optimize","safe_path")
EXPECTED_FLAGS=dict(zip(FLAG_NAMES,(1,1,1,1,1,0,1)))
def hex_digest(value):
    return type(value) is str and len(value)==64 and all(c in "0123456789abcdef" for c in value)
def check_handoff(payloads,artifacts,record,report,terminal):
    required={"ISOLATION_BEGIN.txt","ISOLATION_AFTER.json","TOOL_OBSERVATION.json",
              "CHILD_ENVIRONMENT_HANDOFF.json","original_inputs/ROOT_APPLICATION_SCOPE_GO_V2.json",
              "QUALIFICATION.BEGIN.json","QUALIFICATION.RETURN.json",
              "qualification/EXECUTION_INPUT.json","qualification/EXECUTION_RESULT.json",
              "DERIVED_APPLICATION_GO.json"}
    present=sorted(required & payloads.keys()); missing=sorted(required-payloads.keys())
    review={"status":"INCOMPLETE_RETAINED_HANDOFF","present":present,"missing":missing,
            "checked_stages":[],"scope":"Metadata of original fixed producers; no environment values or code execution."}
    if not {"ISOLATION_BEGIN.txt","ISOLATION_AFTER.json","TOOL_OBSERVATION.json"} <= payloads.keys():
        return review
    need(len(payloads["ISOLATION_BEGIN.txt"])<=16384,"bounded isolation BEGIN")
    begin=ast.literal_eval(payloads["ISOLATION_BEGIN.txt"].decode("ascii"))
    after=parse(payloads["ISOLATION_AFTER.json"]); tool=parse(payloads["TOOL_OBSERVATION.json"])
    resources=parse(artifacts["hepta-process-resources.json"])
    need(type(begin) is dict and set(begin)=={"schema","capsule","entry_flags",
         "override_environment_keys_only","pythonpath_present","pythonpath_bytes",
         "same_pid_exec_environment_unchanged"}
         and begin["schema"]=="hepta.mem.direct-quarter.isolation-begin.v2"
         and begin["same_pid_exec_environment_unchanged"] is True,"original isolation BEGIN schema")
    need(type(begin["capsule"]) is str,"original numeric capsule")
    capsule=tuple(int(x) for x in begin["capsule"].split(","))
    need(len(capsule)==11 and begin["capsule"]==",".join(map(str,capsule))
         and capsule[0]>0 and capsule[1]>=0 and capsule[2]>0 and capsule[3]>0,"canonical clock/PID capsule")
    original_flags=dict(zip(FLAG_NAMES,capsule[4:]))
    need(begin["entry_flags"]==after["original_flags"]==original_flags
         and all(type(v) is int and v>=0 for v in original_flags.values()),"original flags preserved")
    need(after["actual_flags"]==tool["actual_wrapper_flags"]==EXPECTED_FLAGS
         and all(type(v) is int for v in after["actual_flags"].values())
         and after["actual_pycache_prefix"]=="/dev/null"
         and type(after["same_pid_exec_count"]) is int and after["same_pid_exec_count"]==1
         and after["provider_bootstrap_is_a_trusted_pre_entry_stage"] is True,"actual isolated flags/one exec")
    need(after["pid"]==capsule[2]==resources["pid"] and after["process_group"]==capsule[3]
         and capsule[2]==capsule[3] and after["original_clock_ns"]==capsule[0]
         and after["original_cpu_ns"]==capsule[1],"same SDK scientific PID/group and original clocks")
    need(resources["schema"]=="hepta-colab-private-process-resource-cpu600-v1"
         and resources["code_sha256"]==WRAPPER_SHA
         and resources["profile"]["wall_seconds"]==600,"actual CPU600 pre-exec attestation")
    need(type(begin["pythonpath_present"]) is bool and type(begin["pythonpath_bytes"]) is int
         and begin["pythonpath_bytes"]>=0,"original PYTHONPATH presence/extent")
    expected_overrides=[b"PYTHONPATH"] if begin["pythonpath_present"] and begin["pythonpath_bytes"] else []
    need(begin["override_environment_keys_only"]==expected_overrides
         and tool["override_environment_keys_only"]==[x.decode("ascii") for x in expected_overrides],
         "original and isolated override observations")
    observed=terminal["observed_monotonic_ns"]; deadline=terminal["original_deadline_ns"]
    need(type(observed) is int and type(deadline) is int and deadline==capsule[0]+300_000_000_000
         and 0<=report["wall_ns_before_archive"]<=report["wall_ns_through_archive"]<=observed-capsule[0],
         "original clock/deadline and archive observation order")
    if report.get("status")=="PASS" and terminal.get("status")=="PASS":
        need(observed<deadline,"original single terminal sample within unchanged budget")
    review.update(checked_stages=["isolation_originals","same_pid_group","flags","original_deadline"],
                  original_flags=original_flags,actual_flags=after["actual_flags"],
                  original_started_monotonic_ns=capsule[0],original_deadline_ns=deadline,
                  original_terminal_observed_ns=observed,pid=capsule[2],process_group=capsule[3],
                  provider_bootstrap_scope="Trusted stage before first wrapper sample; not retrospectively timed here.")
    if missing: return review
    handoff=parse(payloads["CHILD_ENVIRONMENT_HANDOFF.json"])
    parent,child=handoff["parent_keys"],handoff["child_keys"]
    need(type(parent) is list and type(child) is list
         and all(type(x) is str for x in parent+child)
         and parent==sorted(set(parent)) and child==sorted(set(child)),"environment key sets")
    removed=["PYTHONPATH"] if begin["pythonpath_present"] else []
    need(("PYTHONPATH" in parent)==begin["pythonpath_present"] and "PYTHONPATH" not in child
         and child==[x for x in parent if x!="PYTHONPATH"]
         and handoff["schema"]=="hepta.mem.direct-quarter.child-environment.v2"
         and handoff["parent_environment_unchanged"] is True and handoff["removed_keys"]==removed
         and handoff["added_keys"]==[] and handoff["changed_surviving_keys"]==[],"single-key child handoff")
    need(all(hex_digest(handoff[k]) for k in ("parent_environment_sha256","child_environment_sha256")),
         "retained environment map digest shapes")
    if begin["pythonpath_present"]:
        need(handoff["omitted_value_bytes"]==begin["pythonpath_bytes"]
             and hex_digest(handoff["omitted_value_sha256"]),"omitted value length and digest")
        if begin["pythonpath_bytes"]==0:
            need(handoff["omitted_value_sha256"]==sha(b""),"empty omitted value identity")
    else:
        need(begin["pythonpath_bytes"]==0 and handoff["omitted_value_bytes"] is None
             and handoff["omitted_value_sha256"] is None
             and handoff["parent_environment_sha256"]==handoff["child_environment_sha256"],
             "absent key leaves identical environment")
    scope_raw=payloads["original_inputs/ROOT_APPLICATION_SCOPE_GO_V2.json"]
    scope=parse(scope_raw); derived_raw=payloads["DERIVED_APPLICATION_GO.json"]; derived=parse(derived_raw)
    fixed={"decision":"GO","request_id":REQUEST,"wrapper_sha256":WRAPPER_SHA,
           "derive_child_go_from_actual_cloud_python_and_output":True,
           "wrapper_same_pid_isolation_exec_count":1,"qualification_child_only_omitted_environment_keys":["PYTHONPATH"],
           "parent_environment_unchanged":True,"stage":"application_qualification",
           "source_manifest_sha256":SOURCE_SHA,"build_result_sha256":BUILD_SHA,"library_sha256":LIBRARY_SHA,
           "object_sha256":OBJECT_SHA,"frame_review_sha256":FRAME_SHA,"artifact_admission_sha256":ADMISSION_SHA,
           "compiler_f0_max":0,"application_f0_exact":33,"host_rejections_exact":6,
           "application_runner_wall_seconds":120,"qualification_child_wall_seconds":30,
           "retained_checker_wall_seconds":30,"retained_qualification_logical_bytes_max":8388608,
           "maximum_native_call_stack_bytes":4496}
    need(all(type(scope.get(k)) is type(v) and scope[k]==v for k,v in fixed.items()),"root V2 scope identity")
    need(report["root_scope_go_sha256"]==sha(scope_raw),"original root scope report binding")
    private=record["receipts"]["observation"]["private_inputs"]
    rows=private["files"]
    need(len(rows)==2 and {x["name"] for x in rows}=={"APPLICATION_INPUT_V1.tar.gz","ROOT_APPLICATION_SCOPE_GO_V2.json"}
         and private["router_binding"]["intent_sha256"]==DIGEST
         and private["router_binding"]["task_id"]==REQUEST,"SDK private input/actual plan binding")
    bodies={"APPLICATION_INPUT_V1.tar.gz":payloads["original_inputs/APPLICATION_INPUT_V1.tar.gz"],
            "ROOT_APPLICATION_SCOPE_GO_V2.json":scope_raw}
    need(all(row["bytes"]==len(bodies[row["name"]]) and row["sha256"]==sha(bodies[row["name"]]) for row in rows),
         "retained GO and packet vs original SDK input pins")
    call=parse(payloads["QUALIFICATION.BEGIN.json"]); returned=parse(payloads["QUALIFICATION.RETURN.json"])
    actual=parse(payloads["qualification/EXECUTION_INPUT.json"]); execution=parse(payloads["qualification/EXECUTION_RESULT.json"])
    cwd=call["cwd"]; py=tool["python_executable"]
    need(type(cwd) is str and cwd.startswith("/") and ".." not in PurePosixPath(cwd).parts
         and call["timeout_seconds"]==150 and call["automatic_retry"] is False
         and call["inherits_original_process_group"] is True,"one inherited-group bounded child command")
    expected=[py["path"],"-I","-S","-B","-X","pycache_prefix="+cwd+"/empty-application-pycache-prefix",
              cwd+"/input/candidate/source/run_direct_qualification.py",
              "--source-manifest",cwd+"/input/candidate/SOURCE_MANIFEST_V1.json",
              "--source-manifest-sha256",SOURCE_SHA,"--library",cwd+"/input/build/libmem_direct_quarter.so",
              "--library-sha256",LIBRARY_SHA,"--build-result",cwd+"/input/build/BUILD_RESULT.json",
              "--build-result-sha256",BUILD_SHA,"--artifact-admission",cwd+"/input/review/ELF_ADMISSION_V1.json",
              "--artifact-admission-sha256",ADMISSION_SHA,"--execution-go",cwd+"/DERIVED_APPLICATION_GO.json",
              "--execution-go-sha256",sha(derived_raw),"--output",cwd+"/qualification"]
    need(call["argv"]==expected and actual["argv"]==expected[6:],"actual fixed isolated child argv")
    fixed_child={"schema":"hepta.mem.direct-quarter.application-go.v1","decision":"GO",
                 "output_directory":cwd+"/qualification","source_manifest_sha256":SOURCE_SHA,
                 "library_sha256":LIBRARY_SHA,"library_bytes":17256,"build_result_sha256":BUILD_SHA,
                 "artifact_admission_sha256":ADMISSION_SHA,"python_sha256":py["sha256"],
                 "native_calls":33,"host_refusals":6,"maximum_wrapper_seconds":120,
                 "root_scope_sha256":sha(scope_raw)}
    need(all(type(derived.get(k)) is type(v) and derived[k]==v for k,v in fixed_child.items())
         and actual["go"]==derived and execution["execution_go_sha256"]==sha(derived_raw),
         "derived child GO and original child input/result")
    need(actual["forbidden_override_keys_present"]==[]
         and actual["python"]["path"]==py["path"] and actual["python"]["sha256"]==py["sha256"]
         and actual["python"]["version"]==tool["python"] and actual["inherited_limits"]==tool["limits"]
         and actual["scope"]=={"Reader":0,"old_MEM":0,"old_trace":0,"official_data":0,"training":0},
         "original child admits empty forbidden keys and unchanged tools/limits/scope")
    start=returned["started_monotonic_ns"]; end=returned["returned_monotonic_ns"]
    inner_start=execution["started_monotonic_ns"]; inner_end=execution["observed_monotonic_ns"]
    need(all(type(x) is int for x in (start,end,inner_start,inner_end))
         and capsule[0]<=start<=inner_start<=inner_end<=end<=observed
         and returned["wall_ns"]==end-start
         and execution["measured_wrapper_wall_ns"]==inner_end-inner_start,
         "nested original monotonic intervals")
    if execution.get("status")=="PASS":
        need(inner_end-inner_start<=120_000_000_000,"original inner whole-run bound")
    review.update(status="PASS_RETAINED_V2_HANDOFF_METADATA",
                  checked_stages=review["checked_stages"]+["root_scope_and_private_inputs","single_key_child_environment",
                                  "fixed_child_command","original_child_input","nested_timing"],
                  root_scope_sha256=sha(scope_raw),derived_child_go_sha256=sha(derived_raw),
                  parent_environment_unchanged_reported=handoff["parent_environment_unchanged"],
                  removed_keys=removed,added_keys=[],changed_surviving_keys=[],
                  omitted_value_bytes=handoff["omitted_value_bytes"],
                  omitted_value_sha256=handoff["omitted_value_sha256"],
                  parent_environment_sha256=handoff["parent_environment_sha256"],
                  child_environment_sha256=handoff["child_environment_sha256"],
                  child_forbidden_override_keys_present=actual["forbidden_override_keys_present"],
                  original_child_wall_ns=returned["wall_ns"],
                  original_inner_wall_ns=execution["measured_wrapper_wall_ns"],
                  original_pins={name:{"bytes":len(payloads[name]),"sha256":sha(payloads[name])} for name in sorted(required)},
                  limits="Fixed-source producer assertions plus retained key sets, flags and child input. Values were deliberately not retained; nonempty omitted-value/full-environment hashes cannot be independently recomputed. No arbitrary environment provenance or crash-atomicity claim. Final receipt/print/exit tails require the original authoritative provider/h terminal.")
    return review

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--collect-stdout",type=Path,required=True); p.add_argument("--collect-sha256",required=True)
    p.add_argument("--collect-bytes",type=int,required=True); p.add_argument("--output",type=Path,required=True)
    args=p.parse_args(); need(__debug__,"unoptimized Python"); os.umask(0o077); out=args.output; safe(out)
    need(not out.exists(),"create-only output"); out.mkdir(mode=0o700); start=time.monotonic_ns()
    answer={"schema":"hepta.mem.direct-quarter.application-retained.v2","status":"FAIL",
            "new_native_calls":0,"new_compiler_calls":0,"candidate_imports":0,
            "original_checker_reexecuted":False,"new_oracle_evaluations":0}
    try:
        cp={"path":str(args.collect_stdout),"bytes":args.collect_bytes,"sha256":args.collect_sha256}
        collected,ci=read_pin(cp,262144); envelope=parse(collected)
        need(envelope["ok"] is True,"SDK collect failure"); record=envelope["result"]
        need(record["request_id"]==REQUEST and record["digest"]==DIGEST and record["provider"]=="colab",
             "fixed actual SDK request")
        observed=record["receipts"]["observation"]
        need(observed["code_sha256"]==WRAPPER_SHA and observed["submit_attempts"]==1,"actual wrapper/one submission")
        put(out/"collection.stdout.json",collected)
        rows=record["outputs"]["files"]
        need(len(rows)<=13 and len({x["name"] for x in rows})==len(rows)
             and {x["name"] for x in rows}<=NAMES,"bounded declared artifact names")
        base=Path(record["outputs"]["directory"]); artifacts={}; originals={}
        for row in rows:
            need(Path(row["path"])==base/"artifacts"/row["name"],"SDK artifact path")
            body,identity=read_pin(row,4<<20); artifacts[row["name"]]=body
            originals[row["path"]]=(row,body,identity); put(out/"artifacts"/row["name"],body)
        need(sum(map(len,artifacts.values()))<=64<<20,"total artifact bound")
        doc(out/"ORIGINAL_PINS.json",{"collection":cp,"artifacts":rows,"logs":record["outputs"]["logs"]})
        for name,row in record["outputs"]["logs"].items():
            need(name in ("stdout","stderr"),"log name")
            body,identity=read_pin(row,8<<20); originals[row["path"]]=(row,body,identity)
            put(out/"logs"/(name+".log"),body)
        need(set(artifacts)==NAMES,"incomplete artifacts preserved; no reconstructed archive claim")
        archive=parse(artifacts[PREFIX+"_ARCHIVE.json"])
        need([x["path"] for x in archive["parts"]]==PARTS,"ordered eight parts")
        for row in archive["parts"]:
            need((len(artifacts[row["path"]]),sha(artifacts[row["path"]]))==(row["bytes"],row["sha256"]),"part pin")
        compressed=b"".join(artifacts[x] for x in PARTS)
        need(len(compressed)==archive["bytes"]<=32<<20 and sha(compressed)==archive["sha256"],"whole archive")
        put(out/"APPLICATION_RAW_V2.tar.gz",compressed)
        expected=archive["members"]
        need(0<len(expected)<=8192 and len({x["path"] for x in expected})==len(expected)
             and sum(x["bytes"] for x in expected)<=32<<20,"raw inventory bound")
        for row in expected:
            relative(row["path"]); need(type(row["bytes"]) is int and 0<=row["bytes"]<=4<<20,"member extent")
        with gzip.GzipFile(fileobj=io.BytesIO(compressed),mode="rb") as f: tar_raw=f.read((64<<20)+1)
        need(len(tar_raw)<=64<<20,"bounded decoded tar")
        payloads={}
        with tarfile.open(fileobj=io.BytesIO(tar_raw),mode="r:") as tar:
            for item in tar:
                need(len(payloads)<len(expected),"extra member"); relative(item.name)
                need(item.isfile() and not item.issparse() and item.linkname==""
                     and set(item.pax_headers)<= {"path"} and item.name not in payloads
                     and 0<=item.size<=4<<20,"ordinary unique member")
                body=tar.extractfile(item).read((4<<20)+1)
                need(len(body)==item.size,"member body"); payloads[item.name]=body
        need(set(payloads)=={x["path"] for x in expected},"complete member set")
        for row in expected:
            body=payloads[row["path"]]
            need((len(body),sha(body))==(row["bytes"],row["sha256"]),"original member identity")
            put(out/"raw"/relative(row["path"]),body)
        put(out/"ARCHIVE_MANIFEST_ORIGINAL.json",artifacts[PREFIX+"_ARCHIVE.json"])
        def js(name): return parse(payloads[name])
        report=parse(artifacts[PREFIX+"_RESULT.json"]); terminal=parse(artifacts[PREFIX+"_TERMINAL.json"])
        need(terminal["result_sha256"]==sha(artifacts[PREFIX+"_RESULT.json"]),"terminal/result binding")
        try:
            handoff=check_handoff(payloads,artifacts,record,report,terminal)
        except BaseException:
            handoff={"status":"FAIL_RETAINED_V2_HANDOFF_METADATA","error":traceback.format_exc(),
                     "scope":"Original bytes remain retained; failed metadata never qualifies the application."}
        doc(out/"V2_HANDOFF_REVIEW.json",handoff)
        source_intact=False
        if "input/candidate/SOURCE_MANIFEST_V1.json" in payloads:
            source_raw=payloads["input/candidate/SOURCE_MANIFEST_V1.json"]
            if sha(source_raw)==SOURCE_SHA:
                source_rows=parse(source_raw)["source_files"]
                source_intact=(len(source_rows)==23 and len({x["path"] for x in source_rows})==23 and all(
                    "input/candidate/"+x["path"] in payloads and
                    len(payloads["input/candidate/"+x["path"]])==x["bytes"] and
                    sha(payloads["input/candidate/"+x["path"]])==x["sha256"] for x in source_rows))
        begins=[]; returns=[]; statuses=[]; f0_wall=f0_cpu=0
        if source_intact:
            protocol=js("input/candidate/PROTOCOL_V1.json"); roster=protocol["frozen_native_roster"]
            need(len(roster)==33 and len(set(roster))==33 and len(protocol["frozen_host_roster"])==6,"frozen count")
            for index,name in enumerate(roster,1):
                case="qualification/science/native/"+name+"/"
                bname,rname=case+"BEGIN.json",case+"RETURN.json"
                if bname not in payloads:
                    need(rname not in payloads,"RETURN without BEGIN"); continue
                begin=js(bname); begins.append(index)
                need(begin["case_id"]==name and begin["index"]==index and begin["library"]["sha256"]==LIBRARY_SHA,"BEGIN binding")
                if rname not in payloads: continue
                returned=js(rname)
                need(all(returned.get(k)==v for k,v in begin.items()) and returned["return_confirmed"] is True
                     and returned["native_calls"]==1 and type(returned["status_u32"]) is int
                     and 0<=returned["status_u32"]<1<<32,"RETURN binding")
                bodies=[payloads[case+x+".after.bin"] for x in ("input","output","workspace")]
                need(returned["after_sha256"]==[sha(x) for x in bodies],"full original raw RETURN buffers")
                need(returned["call_returned_monotonic_ns"]-returned["call_started_monotonic_ns"]==
                     returned["wall_ns_around_f0"]>=0 and returned["process_cpu_ns_around_f0"]>=0,"recorded f0 interval")
                returns.append(index); statuses.append(returned["status_u32"])
                f0_wall+=returned["wall_ns_around_f0"]; f0_cpu+=returned["process_cpu_ns_around_f0"]
            need(begins==list(range(1,len(begins)+1)),"BEGIN prefix")
        summary={"schema":"hepta.mem.direct-quarter.retained-receipt-summary.v2",
                 "status":"FAILED_OR_UNCONFIRMED_ORIGINAL_QUALIFICATION",
                 "recorded_BEGIN":len(begins),"verified_RETURN":len(returns),
                 "observed_unpaired_BEGIN":len(begins)-len(returns),
                 "conservative_call_interval":[len(returns),33 if source_intact else None],
                 "original_reported_interval":report.get("application_f0_call_interval"),
                 "isolation_handoff_review":handoff,
                 "retained_source_bytes_intact":source_intact,
                 "complete_return_statuses":statuses,"retained_f0_wall_ns":f0_wall,
                 "retained_f0_process_cpu_ns":f0_cpu,
                 "cost_scope":"Sum of complete retained f0 intervals only; not full scientific/provider cost.",
                 "original_checker_reexecuted":False,"new_native_calls":0,"new_oracle_evaluations":0,
                 "scope":"Fixed artificial ABI qualification only; no task learning, owner integration or RSI claim."}
        if report.get("status")=="PASS" and terminal.get("status")=="PASS":
            need(handoff["status"]=="PASS_RETAINED_V2_HANDOFF_METADATA","V2 metadata handoff must independently close")
            need(source_intact and len(begins)==len(returns)==33,"PASS requires complete original source and calls")
            need(record["state"]=="COLLECTED" and record["outcome"]["compute_succeeded"] is True
                 and observed["state"]=="succeeded" and observed["cloud_execution_stopped"] is True
                 and record["receipts"]["release"]["phase"]=="released"
                 and record["effects"]["release"]["status"]=="confirmed"
                 and record["outputs"]["missing_expected_artifacts"]==[]
                 and record["input_verification"]["state"]=="all_private_bytes_verified_before_and_after_child",
                 "actual provider/input/release gate")
            need(sha(payloads["CLOUD_WRAPPER.py"])==WRAPPER_SHA and
                 sha(payloads["original_inputs/APPLICATION_INPUT_V1.tar.gz"])==PACKET_SHA,"actual executed fixed source/input")
            need(terminal["observed_monotonic_ns"]<terminal["original_deadline_ns"]
                 and report["source_manifest_sha256"]==SOURCE_SHA and report["library_sha256"]==LIBRARY_SHA
                 and report["application_f0_call_interval"]==[33,33] and report["source_guard_after"] is True
                 and report["new_compiler_f0"]==0,"wrapper terminal scope")
            execution=js("qualification/EXECUTION_RESULT.json")
            checked=js("qualification/ARTIFACT_CHECK.json")
            science=js("qualification/science/QUALIFICATION_RESULT.json")
            need(execution["status"]=="PASS" and execution["source_intact"] is True
                 and execution["call_count"]=={"begin":33,"confirmed_return":33,"total_call_interval":[33,33]}
                 and execution["artifact_check_sha256"]==sha(payloads["qualification/ARTIFACT_CHECK.json"])
                 and execution["qualification_sha256"]==sha(payloads["qualification/science/QUALIFICATION_RESULT.json"]),
                 "original runner/checker/science linkage")
            need(checked["status"]=="PASS" and checked["native"]==33 and checked["native_success"]==10
                 and checked["native_refusal"]==23 and checked["host_refusal"]==6
                 and checked["native_unknown_intervals"]==0,"original checker counts")
            actual_science={name[len("qualification/science/"):]:{"bytes":len(raw),"sha256":sha(raw)}
                            for name,raw in payloads.items() if name.startswith("qualification/science/")}
            need(checked["original_files"]==actual_science,"original checker inventory vs every retained scientific byte")
            need(science["status"]=="PASS" and science["native_begin"]==science["native_confirmed_return"]==33
                 and science["native_unknown_intervals"]==0 and science["native_success"]==statuses.count(128)==10
                 and science["native_refusal"]==23 and science["host_refusal"]==6
                 and science["library"]["sha256"]==LIBRARY_SHA,"actual scientific counts")
            for label in ("QUALIFICATION","CHECK_RETAINED"):
                command=js("qualification/"+label+".RETURN.json")
                need(command["exit_code"]==0 and command["timeout"] is False,"original inner/checker command terminal")
                for stream in ("stdout","stderr"):
                    raw=payloads["qualification/"+label+"."+stream]
                    need(command[stream]=={"bytes":len(raw),"sha256":sha(raw)},"original command logs")
            parent=js("QUALIFICATION.RETURN.json")
            need(parent["exit_code"]==0 and parent["timed_out"] is False,"original outer application command")
            for stream in ("stdout","stderr"):
                raw=payloads["QUALIFICATION."+stream]
                need(parent[stream]=={"bytes":len(raw),"sha256":sha(raw)},"outer command logs")
            need(f0_wall<=science["whole_inner_wall_ns_before_result"]
                 and f0_cpu<=science["whole_inner_process_cpu_ns_before_result"],"recorded inner costs include f0 prefix")
            summary.update(status="PASS_ORIGINAL_33_NATIVE_6_HOST_METADATA_LINKAGE",
                           conservative_call_interval=[33,33],native_success=10,native_refusal=23,host_refusal=6,
                           original_artifact_check_sha256=sha(payloads["qualification/ARTIFACT_CHECK.json"]),
                           original_execution_sha256=sha(payloads["qualification/EXECUTION_RESULT.json"]),
                           native_unknown_intervals=0,original_checker_files=len(actual_science),
                           original_runner_wall_ns=execution["measured_wrapper_wall_ns"],
                           original_runner_cpu_ns=execution["coordinator_cpu_ns"],
                           original_waited_children_cpu_seconds=execution["children_cpu_seconds"],
                           original_runner_peak_rss_bytes=execution["coordinator_peak_rss_bytes"],
                           original_max_individual_child_peak_rss_bytes=execution["maximum_individual_child_peak_rss_bytes"],
                           cost_tail="Original report/terminal write and process exit need the external provider/h termination; peaks are not simultaneous tree RSS.")
        for row in expected:
            body,_=read_pin(pin(out/"raw"/row["path"],payloads[row["path"]]),4<<20)
            need(body==payloads[row["path"]],"extracted member readback")
        for original,body,identity in originals.values():
            actual,current=read_pin(original,max(original["bytes"],1))
            need(actual==body and current==identity,"collected original changed after extraction")
        need(read_pin(cp,262144)==(collected,ci),"original collection receipt changed")
        need(time.monotonic_ns()-start<90_000_000_000,"bounded metadata inspection")
        doc(out/"RETAINED_SUMMARY_V2.json",summary)
        answer.update(status="PASS_RETAINED_BYTES_ONLY",original_artifacts=len(rows),members=len(expected),
                      member_bytes=sum(x["bytes"] for x in expected),
                      archive=pin(out/"APPLICATION_RAW_V2.tar.gz",compressed),collection_pin=cp,
                      qualification_status=summary["status"],
                      original_source_unchanged=source_intact,all_original_before_after_pins_equal=True,
                      elapsed_ns_before_final_receipt=time.monotonic_ns()-start,
                      scope="Archive and original receipt consistency only. No original checker, oracle, candidate, native or model rerun.")
    except BaseException: answer["error"]=traceback.format_exc()
    doc(out/"COLLECTION_CHECK_V2.json",answer); print(json.dumps(answer,sort_keys=True),flush=True)
    return 0 if answer["status"]=="PASS_RETAINED_BYTES_ONLY" else 1
if __name__=="__main__": raise SystemExit(main())
