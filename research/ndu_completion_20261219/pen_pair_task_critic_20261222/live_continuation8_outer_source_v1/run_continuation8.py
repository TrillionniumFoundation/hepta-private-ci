"""One fixed live8 build/call. Original bounded IO, compiler profile, preparation and Owner."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1")
SOURCE=ROOT/"source_continuation8_v1"
START=time.monotonic()
PROFILE={"continuation":dict(H_seconds=600,work_seconds=540,final_seconds=580,
    memory_bytes=8589934592,cpu_percent=200)}
BOOT=dict(reads=0,returned_bytes=0)
LAST_RESULT={}
BYTE_PIN=dict(bytes=9535,sha256="f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
OWNER_PIN=dict(bytes=10535,sha256="3c367989a3344b7870ff00065ca9ae222977f16e5e3ffac1fce3787bf2302c1e")
NATIVE_NAME="hepta-pen-pair-experiment"

def need(ok,why):
    if not ok: raise ValueError(why)
def pin(raw): return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
def stamp(s): return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def boot(path,cap):
    need(time.monotonic()<START+30,"bootstrap_deadline")
    st=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(st.st_mode) and st.st_nlink==1 and
         0<=st.st_size<=cap and BOOT["reads"]<4,"fixed_small_bootstrap")
    BOOT["reads"]+=1
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(st),"bootstrap_open")
        raw=stream.read(st.st_size+1);BOOT["returned_bytes"]+=len(raw)
        need(len(raw)==st.st_size and stamp(os.fstat(stream.fileno()))==stamp(st)==stamp(path.lstat()),
             "whole_stable_bootstrap")
    return raw
def closed(h,expected):
    need(type(h) is dict and set(h)=={"job_id","request_digest","exit_code","complete","durable",
        "terminal_confirmed","stdout_eof","stderr_eof","cancelled","timed_out"} and
        type(h["job_id"]) is str and h["job_id"] and type(h["request_digest"]) is str and
        len(h["request_digest"])==64 and set(h["request_digest"])<=set("0123456789abcdef") and
        type(h["exit_code"]) is int and h["exit_code"]==expected and
        all(h[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")) and
        h["cancelled"] is h["timed_out"] is False,"Root_accepted_closed_prerequisite")
def main():
    global LAST_RESULT
    need(len(sys.argv)==7 and sys.argv[1]=="--phase" and sys.argv[3]=="--source-freeze-sha256"
         and sys.argv[5]=="--authority-sha256" and sys.argv[2] in PROFILE,"fixed_stage_arguments")
    phase=sys.argv[2];limits=PROFILE[phase];work=START+limits["work_seconds"];final=START+limits["final_seconds"]
    out=ROOT/"continuation8_run_v1"
    authority=ROOT/"AUTH_continuation8_v1.json"
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
         and Path(__file__).resolve()==SOURCE/"run_continuation8.py" and ROOT.resolve(strict=True)==ROOT
         and not os.path.lexists(out),"fixed_isolated_create_only_entry")
    os.umask(0o077)
    fr=boot(SOURCE/"SOURCE_FREEZE.json",65536);ar=boot(authority,262144)
    need(pin(fr)["sha256"]==sys.argv[4] and pin(ar)["sha256"]==sys.argv[6],"Root_fixed_source_AUTH_bytes")
    freeze,auth=json.loads(fr),json.loads(ar)
    need(freeze["schema"]=="hepta.pen-continuation.execution-freeze.v1" and
         freeze["source_root"]==str(SOURCE) and 1<=len(freeze["files"])<=40 and
         all(type(n) is str and "/" not in n and "\\" not in n and n not in (".","..","SOURCE_FREEZE.json")
             for n in freeze["files"]) and
         {p.name for p in SOURCE.iterdir()}==set(freeze["files"])|{"SOURCE_FREEZE.json"},
         "whole_flat_frozen_source_inventory")
    need(set(auth)=={"schema","approved","phase","source_freeze","source_root","output_root",
                     "limits","source_publication","prerequisites","inputs"} and
         auth["schema"]=="hepta.pen-continuation.authority.v1" and auth["approved"] is True and
         auth["phase"]==phase and auth["source_freeze"]==pin(fr) and
         auth["source_root"]==str(SOURCE) and auth["output_root"]==str(out) and auth["limits"]==limits and
         type(auth["source_publication"]) is str and len(auth["source_publication"])==40 and
         set(auth["source_publication"])<=set("0123456789abcdef"),"Root_only_current_stage_authority")
    need(freeze["files"]["byte_inputs.py"]==BYTE_PIN and
         freeze["files"]["owned_command.py"]==OWNER_PIN,"unchanged_original_IO_and_Owner")
    need(pin(boot(SOURCE/"byte_inputs.py",65536))==BYTE_PIN,"bootstrap_original_reader")
    sys.path.insert(0,str(SOURCE))
    bio=importlib.import_module("byte_inputs")
    before={};source_raw={}
    for name,expected in freeze["files"].items():
        p,raw,meta=bio.read_file(SOURCE/name,work,1048576,keep=True)
        need(p==expected,"full_source_pin:"+name);source_raw[name]=raw
        before[str(SOURCE/name)]=dict(pin=p,metadata=meta)
    for path,raw in ((SOURCE/"SOURCE_FREEZE.json",fr),(authority,ar)):
        p,again,meta=bio.read_file(path,work,len(raw),keep=True)
        need(again==raw,"source_AUTH_full_join");before[str(path)]=dict(pin=p,metadata=meta)
    plan=json.loads(source_raw["EXECUTION_PLAN.json"])
    need(plan["source_root"]==str(SOURCE) and plan["profiles"]==PROFILE and
         set(plan["source_names"])==set(freeze["files"]) and
         plan["source_core"]=={n:freeze["files"][n] for n in plan["source_core"]},"fixed_entry_plan")
    record=dict(entry_schema="hepta.pen-continuation.entry.v1",phase=phase,source_freeze=pin(fr),authority=pin(ar),
        source_before=before,source_after={},entry_error=None,entry_cleanup=[],bootstrap_IO=BOOT,
        source_publication=auth["source_publication"],accepted_parents=plan["accepted_parents"])
    result=dict(passed=False,first_error=None);LAST_RESULT=result;extra=[]
    try:
        need(sys.executable=="/usr/bin/python3.14","fixed_stdlib_compile_interpreter")
        need(set(auth["prerequisites"])=={"data_H","compile_H","original_science_H","reconciliation_H","reconciliation"},
             "fixed_real_parent_and_readonly_reconciliation_scope")
        closed(auth["prerequisites"]["data_H"],0);closed(auth["prerequisites"]["compile_H"],0)
        closed(auth["prerequisites"]["original_science_H"],1)
        closed(auth["prerequisites"]["reconciliation_H"],0)
        need(auth["prerequisites"]["original_science_H"]["job_id"]=="1a2b1adfb7d-d253-2e25b" and
             auth["prerequisites"]["original_science_H"]["request_digest"]==
             "321e0030d25e71a3a54f5214d6a6ac8dafb7c55dba56f1502ac66f15c278462a",
             "exact_original_failed_scientific_H")
        need(auth["prerequisites"]["data_H"]==plan["accepted_parents"]["data_H"],
             "same_fixed_accepted_data_H")
        import pen_continuation_build
        import pen_continuation_live
        for name in plan["loaded_modules"]:
            need(Path(sys.modules[name].__file__).resolve()==SOURCE/(name+".py"),
                 "actual_frozen_local_module:"+name)
        record["parent_admission"]={"accepted":False}
        admitted=pen_continuation_live.admit(auth["inputs"],auth["prerequisites"]["reconciliation"],
            work,extra,record["parent_admission"])
        base=json.loads(source_raw["BASE_PEN_PLAN.json"])
        result=pen_continuation_build.compile_stage(SOURCE,out,base,source_raw,admitted,work,final,result)
    except BaseException as exc:
        record["entry_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
    for path,item in list(before.items())+[(r["path"],r) for r in extra]:
        try:
            p,_,meta=bio.read_file(Path(path),final,max(1,item["pin"]["bytes"]))
            current=dict(pin=p,metadata=meta)
            record["source_after"][path]=current
            need(current=={k:item[k] for k in ("pin","metadata")},"complete_entry_input_first_last")
        except BaseException as exc:
            record["entry_cleanup"].append(dict(path=path,type=type(exc).__name__,message=str(exc)[:2000]))
    record["extra_inputs_before"]=extra
    if bio.CLEANUP:
        record["entry_cleanup"].append(dict(stage="original_byte_reader_cleanup",errors=list(bio.CLEANUP)))
    result["entry"]=record
    stage_pass=result.get("passed") is True and record["entry_error"] is None and not record["entry_cleanup"] and not bio.CLEANUP
    result["passed"]=stage_pass
    result["original_science_quality_passed"]=record.get("parent_admission",{}).get("original_quality_passed")
    result["new_quality_gain"]=None
    if out.exists():
        raw=(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(raw)<=6*1024**2,"continuation_result_cap");bio.write_new(out/"RESULT.json",raw)
        need(bio.raw_file(out/"RESULT.json",final,len(raw))==raw,"continuation_RESULT_full_readback")
        files={}
        command_names={n+"."+s for n in ("compile_continuation_binary","live_continuation8")
            for s in ("argv.json","stdin.bin","stdout.bin","stderr.bin","receipt.json")}
        for path in sorted(out.iterdir()):
            if path.is_dir() and not path.is_symlink():
                if path.name=="execution_artifacts":
                    for child in sorted(path.iterdir()):
                        need(child.name in pen_continuation_build.ARTIFACT_NAMES,"fixed_retained_manifest_member")
                        p,_,meta=bio.read_file(child,final,pen_continuation_build.ARTIFACT_COPY_CAP)
                        observed=dict(path=str(child),pin=p,metadata=meta)
                        need(observed==result["execution_artifacts_after"][child.name],
                             "retained_manifest_metadata_full_join")
                        files["execution_artifacts/"+child.name]=p
                    need(len(files)<=32 and sum(r["bytes"] for r in files.values())<=96*1024**2,
                         "evidence_includes_retained_artifact")
                    continue
                need(path.name in {"workspace","vendor","cargo_home","target","tmp"},"only_owned_build_directories")
                continue
            need(path.name in command_names|{"RESULT.json"},"only_two_original_owner_prefixes_and_result")
            cap=(6*1024**2 if path.name=="RESULT.json" else 262144 if path.name.endswith(".stdin.bin")
                else 8192 if path.name.endswith(".argv.json") else 1048576 if path.name.endswith(".receipt.json")
                else 16*1024**2 if path.name.startswith("compile_continuation_binary.") else 4*1024**2)
            files[path.name]=bio.file_identity(path,final,cap)
            need(len(files)<=32 and sum(r["bytes"] for r in files.values())<=96*1024**2,"continuation_evidence_cap")
        if stage_pass:
            need(set(files)==command_names|{"RESULT.json","execution_artifacts/inference"},
                 "all_twelve_original_outputs_retained")
            need(files["live_continuation8.stdin.bin"]==result["live"]["request"]
                and files["compile_continuation_binary.stdin.bin"]==pin(b""),"whole_original_stdin_after_join")
            for item in result["commands"]:
                name=item["name"]
                for key in ("stdout","stderr","receipt"):
                    need(files[name+"."+key+(".json" if key=="receipt" else ".bin")]==item[key+"_pin"],
                         "actual_Owner_full_pin_join")
        manifest=(json.dumps(dict(schema="hepta.pen-continuation.manifest.v1",files=files,
            mechanism_passed=stage_pass,original_science_quality_passed=result["original_science_quality_passed"],
            original_science_exit_code=record.get("parent_admission",{}).get("original_science_exit_code"),
            new_quality_gain=None),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(manifest)<=65536,"continuation_manifest_cap")
        bio.write_new(out/"MANIFEST.json",manifest)
        need(bio.raw_file(out/"MANIFEST.json",final,65536)==manifest,"continuation_manifest_readback")
        rp=pin(raw)
    else: rp=None
    need(not bio.CLEANUP,"no_late_reader_or_writer_cleanup")
    summary=json.dumps(dict(passed=stage_pass,phase=phase,RESULT=rp,entry=record,
        original_science_quality_passed=result.get("original_science_quality_passed"),new_quality_gain=None,automatic_replay_allowed=False,
        elapsed_before_stdout_seconds=time.monotonic()-START,
        partial_before_output=result if not out.exists() else None),sort_keys=True,allow_nan=False)
    need(len(summary.encode())<=1048576,"entry_stdout_one_MiB")
    print(summary,flush=True)
    return 0 if stage_pass else 1
if __name__=="__main__":
    try: raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(passed=False,late_error=dict(type=type(exc).__name__,
            message=str(exc)[:2000]),first_error=LAST_RESULT.get("first_error"),
            entry_error=LAST_RESULT.get("entry",{}).get("entry_error"),
            phase=LAST_RESULT.get("phase"),output_work=LAST_RESULT.get("output_work"),
            automatic_replay_allowed=False),sort_keys=True),flush=True)
        raise SystemExit(1)
