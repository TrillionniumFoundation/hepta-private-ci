"""Fixed build/data/science entry. Original byte reader, Owner, preparation and numerical Epoch."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1")
SOURCE=ROOT/"source_v3"
START=time.monotonic()
PROFILE={
 "build":dict(H_seconds=600,work_seconds=540,final_seconds=580,memory_bytes=8589934592,cpu_percent=200),
 "data":dict(H_seconds=120,work_seconds=90,final_seconds=110,memory_bytes=268435456,cpu_percent=100),
 "science":dict(H_seconds=600,work_seconds=480,final_seconds=540,memory_bytes=2147483648,cpu_percent=100)}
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
def closed(h):
    need(type(h) is dict and set(h)=={"job_id","request_digest","exit_code","complete","durable",
        "terminal_confirmed","stdout_eof","stderr_eof","cancelled","timed_out"} and
        type(h["job_id"]) is str and h["job_id"] and type(h["request_digest"]) is str and
        len(h["request_digest"])==64 and set(h["request_digest"])<=set("0123456789abcdef") and
        type(h["exit_code"]) is int and h["exit_code"]==0 and
        all(h[k] is True for k in ("complete","durable","terminal_confirmed","stdout_eof","stderr_eof")) and
        h["cancelled"] is h["timed_out"] is False,"Root_accepted_closed_prerequisite")
def main():
    global LAST_RESULT
    need(len(sys.argv)==7 and sys.argv[1]=="--phase" and sys.argv[3]=="--source-freeze-sha256"
         and sys.argv[5]=="--authority-sha256" and sys.argv[2] in PROFILE,"fixed_stage_arguments")
    phase=sys.argv[2];limits=PROFILE[phase];work=START+limits["work_seconds"];final=START+limits["final_seconds"]
    out=ROOT/({"build":"compile_run_v3","data":"data_run_v1","science":"science_run_v3"}[phase])
    authority=ROOT/({"build":"AUTH_build_v3.json","data":"AUTH_data_v1.json","science":"AUTH_science_v3.json"}[phase])
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
         and Path(__file__).resolve()==SOURCE/"run_pen_pair.py" and ROOT.resolve(strict=True)==ROOT
         and not os.path.lexists(out),"fixed_isolated_create_only_entry")
    os.umask(0o077)
    fr=boot(SOURCE/"SOURCE_FREEZE.json",65536);ar=boot(authority,262144)
    need(pin(fr)["sha256"]==sys.argv[4] and pin(ar)["sha256"]==sys.argv[6],"Root_fixed_source_AUTH_bytes")
    freeze,auth=json.loads(fr),json.loads(ar)
    need(freeze["schema"]=="hepta.pen-pair.execution-freeze.v1" and
         freeze["source_root"]==str(SOURCE) and 1<=len(freeze["files"])<=40 and
         all(type(n) is str and "/" not in n and "\\" not in n and n not in (".","..","SOURCE_FREEZE.json")
             for n in freeze["files"]) and
         {p.name for p in SOURCE.iterdir()}==set(freeze["files"])|{"SOURCE_FREEZE.json"},
         "whole_flat_frozen_source_inventory")
    need(set(auth)=={"schema","approved","phase","source_freeze","source_root","output_root",
                     "limits","source_publication","prerequisites","inputs"} and
         auth["schema"]=="hepta.pen-pair.stage-authority.v1" and auth["approved"] is True and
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
    record=dict(entry_schema="hepta.pen-pair.entry.v1",phase=phase,source_freeze=pin(fr),authority=pin(ar),
        source_before=before,source_after={},entry_error=None,entry_cleanup=[],bootstrap_IO=BOOT,
        source_publication=auth["source_publication"],actual_previous_portfolio=plan["portfolio_parent"])
    result={};LAST_RESULT=result;extra=[];runtime=None
    try:
        if phase=="build":
            need(sys.executable=="/usr/bin/python3.14","compile_bootstrap_interpreter")
            need(set(auth["prerequisites"])=={"portfolio_H"} and auth["inputs"]=={},
                 "fixed_compile_prerequisite_scope")
            closed(auth["prerequisites"]["portfolio_H"])
            need(auth["prerequisites"]["portfolio_H"]==plan["portfolio_parent"]["H"],
                 "exact_previously_accepted_portfolio_H")
            import pen_pair_build
            base=json.loads(source_raw["BASE_PEN_PLAN.json"])
            result=pen_pair_build.compile_stage(SOURCE,out,base,source_raw,work,final,result)
        elif phase=="data":
            need(sys.executable=="/usr/bin/python3.14" and auth["prerequisites"]=={},
                 "stdlib_data_only_interpreter_and_scope")
            import pen_pair_transport as transport
            need(set(auth["inputs"])=={"archive"},"only_fixed_archive_input")
            need(auth["inputs"]["archive"]["path"]==str(ROOT/"inputs/pendigits.zip"),"one_new_archive_path")
            transport.data_only(auth["inputs"]["archive"],transport.new_output_work(),work,result)
        else:
            need(set(auth["prerequisites"])=={"data_H","compile_H"} and set(auth["inputs"])==
                 {"compile_result","compile_manifest","data_manifest","model","binary"},
                 "fixed_science_actual_prerequisites")
            closed(auth["prerequisites"]["data_H"]);closed(auth["prerequisites"]["compile_H"])
            need(auth["inputs"]["compile_result"]["path"]==str(ROOT/"compile_run_v3/RESULT.json") and
                 auth["inputs"]["compile_manifest"]["path"]==str(ROOT/"compile_run_v3/MANIFEST.json") and
                 auth["inputs"]["data_manifest"]["path"]==str(ROOT/"data_run_v1/DATA_MANIFEST.json") and
                 auth["inputs"]["model"]["path"]==str(ROOT/"compile_run_v3/workspace/codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin"),
                 "only_same_new_stage_outputs_and_original_model")
            historical=json.loads(source_raw["RUNTIME.json"]);venv=Path(historical["executable"]).parent.parent
            need(sys.executable==historical["executable"] and
                 sys.pycache_prefix==str(out/"pycache") and not os.path.lexists(out/"pycache"),
                 "original_numeric_interpreter_and_absent_bytecode")
            sys.path[:]=[str(SOURCE),str(venv/"lib/python3.14/site-packages"),
                         "/usr/lib/python314.zip","/usr/lib/python3.14","/usr/lib/python3.14/lib-dynload"]
            import ctypes
            import numpy as np
            import torch
            import encodings.cp437
            import pen_pair_build
            import pen_pair_science as science
            import pen_pair_transport as transport
            import pen_checks
            from rescore_runtime import Epoch
            need(np.__version__=="2.3.5" and torch.__version__=="2.14.0+cpu"
                 and torch.version.cuda is None and torch.version.hip is None,"original_numeric_packages")
            rounding=ctypes.CDLL(None).fegetround;rounding.argtypes=[];rounding.restype=ctypes.c_int
            need(rounding()==0,"RNE_before_science")
            torch.set_num_threads(1);torch.set_num_interop_threads(1)
            torch.use_deterministic_algorithms(True)
            for n in plan["loaded_science_modules"]:
                need(Path(sys.modules[n].__file__).resolve()==SOURCE/(n+".py"),"actual_frozen_local_module:"+n)
            compiled={}
            for name in ("compile_result","compile_manifest"):
                raw,obs=transport.read(auth["inputs"][name],work,6*1024**2)
                extra.append(obs);compiled[name]=json.loads(raw)
            c=compiled["compile_result"];m=compiled["compile_manifest"]
            need(m["schema"]=="hepta.pen-pair.compile-manifest.v1" and
                 c["schema"]=="hepta.pen-pair.compile-result.v1" and c["passed"] is True
                 and c["first_error"] is None and not c["cleanup_errors"] and not c["python_cleanup"]
                 and c["entry"]["source_freeze"]==pin(fr) and
                 c["entry"]["entry_error"] is None and not c["entry"]["entry_cleanup"]
                 and set(c["wire_cases"])==set(pen_pair_build.NAMES) and len(c["wire_cases"])==8
                 and m["files"]["RESULT.json"]==auth["inputs"]["compile_result"]["pin"]
                 and len(c["commands"])==4 and all(r["complete"] is True for r in c["commands"]),
                 "actual_independent_compile_and_all_wire_cases")
            a=c["execution_artifacts_after"]["inference"]
            original=c["artifacts"]["inference"];saved=original["execution_artifact"]
            need(set(c["execution_artifacts_after"])==set(pen_pair_build.ARTIFACT_NAMES) and
                 a["path"]==str(ROOT/"compile_run_v3/execution_artifacts/inference") and
                 a=={k:saved[k] for k in ("path","pin","metadata")} and saved["complete"] is True and
                 a["pin"]==original["pin"]==c["artifacts_after"]["inference"]["pin"] and
                 all(m["files"]["execution_artifacts/"+name]==c["execution_artifacts_after"][name]["pin"]
                     for name in pen_pair_build.ARTIFACT_NAMES) and
                 auth["inputs"]["binary"]=={k:a[k] for k in ("path","pin")} and
                 stamp(Path(a["path"]).lstat())==a["metadata"],"same_independently_retained_native_artifact")
            record["compile_admission"]=dict(actual_artifact=a,
                original_Cargo_artifact=c["artifacts_after"]["inference"],
                artifact_retention=c["artifact_retention"],
                manifest=auth["inputs"]["compile_manifest"],wire_cases=c["wire_cases"],
                commands=[r["name"] for r in c["commands"]])
            runtime=Epoch(SOURCE,out,historical,plan["current_system"],work,final)
            result["numerical_epoch"]=runtime.obs
            runtime.preflight()
            meter=pen_checks.Meter(out);meter.aggregate_limit=52*1024**2
            env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","RUST_BACKTRACE":"0"}
            science.run_science(auth["inputs"],env,SOURCE,runtime,work,final,meter,result)
            need(rounding()==0 and torch.get_num_threads()==1 and torch.get_num_interop_threads()==1
                 and torch.are_deterministic_algorithms_enabled(),"same_numeric_settings_after")
            meter.sample(out,final,strict=True)
            result["disk"]=meter.report()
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
    if phase=="science" and out.exists():
        try:
            command_root=out/"commands";commands={}
            need(command_root.resolve(strict=True)==command_root and command_root.is_dir(),
                 "same_original_Owner_command_directory")
            names={p+"."+s for p in ("teacher","test") for s in
                   ("argv.json","stdin.bin","stderr.bin","receipt.json")}
            total=0
            for path in sorted(command_root.iterdir()):
                need(path.name in names,"no_unlisted_Owner_output")
                cap=(262144 if path.name.endswith(".stdin.bin") else 65536 if path.name.endswith(".stderr.bin")
                     else 1048576 if path.name.endswith(".receipt.json") else 8192)
                p,raw,meta=bio.read_file(path,final,cap,keep=True);total+=len(raw)
                need(total<=4*1024**2,"four_MiB_Owner_original_files")
                commands[path.name]=dict(pin=p,metadata=meta)
                if path.name.endswith(".receipt.json"):
                    owner_record=json.loads(raw);phase_name=path.name.split(".")[0]
                    if result.get(phase_name,{}).get("receipt") is not None:
                        need(owner_record==result[phase_name]["receipt"],"actual_Owner_receipt_full_join")
                    commands[path.name]["original_receipt"]=owner_record
            record["command_files"]=commands
            if result.get("completed") is True:
                need(set(commands)==names,"all_eight_Owner_files_retained")
        except BaseException as exc:
            record["entry_cleanup"].append(dict(stage="Owner_output_inventory",type=type(exc).__name__,message=str(exc)[:2000]))
    result["entry"]=record
    stage_pass=(result.get("completed") is True if phase=="science" else result.get("passed") is True)
    stage_pass=stage_pass and record["entry_error"] is None and not record["entry_cleanup"] and not bio.CLEANUP
    if phase=="science":
        import pen_pair_transport as transport
        result["completed"]=stage_pass
        work_book=result.get("output_work",transport.new_output_work())
        if out.exists():
            raw=transport.canonical_bytes(result)
            rp=transport.save(out,"RESULT.json",raw,6*1024**2,final,work_book)
            files={r["name"]:r["pin"] for r in work_book["attempts"] if r["complete"]}
            manifest=dict(schema="hepta.pen-pair.science-manifest.v1",files=files,
                command_files={n:r["pin"] for n,r in record.get("command_files",{}).items()},
                completed=stage_pass,quality_passed=result.get("quality_passed"))
            transport.save(out,"MANIFEST.json",transport.canonical_bytes(manifest),65536,final,work_book)
        else: rp=None
    elif phase=="build":
        result["passed"]=stage_pass
        if out.exists():
            raw=(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
            need(len(raw)<=6*1024**2,"compile_result_cap");bio.write_new(out/"RESULT.json",raw)
            need(bio.raw_file(out/"RESULT.json",final,len(raw))==raw,"compile_RESULT_full_readback")
            files={}
            for path in sorted(out.iterdir()):
                if path.is_dir() and not path.is_symlink():
                    if path.name=="execution_artifacts":
                        for child in sorted(path.iterdir()):
                            need(child.name in pen_pair_build.ARTIFACT_NAMES,"fixed_retained_manifest_member")
                            p,_,meta=bio.read_file(child,final,pen_pair_build.ARTIFACT_COPY_CAP)
                            observed=dict(path=str(child),pin=p,metadata=meta)
                            need(observed==result["execution_artifacts_after"][child.name],
                                 "retained_manifest_metadata_full_join")
                            files["execution_artifacts/"+child.name]=p
                        need(len(files)<=32 and sum(r["bytes"] for r in files.values())<=96*1024**2,
                             "compile_evidence_includes_retained_artifacts")
                        continue
                    need(path.name in {"workspace","vendor","cargo_home","target","tmp"},"only_owned_build_directories")
                    continue
                files[path.name]=bio.file_identity(path,final,32*1024**2)
                need(len(files)<=32 and sum(r["bytes"] for r in files.values())<=96*1024**2,"compile_evidence_cap")
            manifest=(json.dumps(dict(schema="hepta.pen-pair.compile-manifest.v1",files=files),
                                 sort_keys=True,separators=(",",":"))+"\n").encode()
            bio.write_new(out/"MANIFEST.json",manifest)
            need(bio.raw_file(out/"MANIFEST.json",final,65536)==manifest,"compile_manifest_readback")
            rp=pin(raw)
        else: rp=None
    else:
        # DATA_RESULT is immutable. ENTRY_RESULT preserves all source-after/partial errors.
        if out.exists():
            raw=(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
            need(len(raw)<=1048576,"data_entry_result_cap")
            bio.write_new(out/"ENTRY_RESULT.json",raw)
            need(bio.raw_file(out/"ENTRY_RESULT.json",final,len(raw))==raw,"data_entry_result_readback")
            files={}
            allowed={"INFERENCE.json","LABELS.json","DATA_RECEIPT.json","DATA_RESULT.json",
                     "DATA_MANIFEST.json","ENTRY_RESULT.json"}
            for path in sorted(out.iterdir()):
                need(path.name in allowed,"only_fixed_data_stage_files")
                files[path.name]=bio.file_identity(path,final,1048576)
            mr=(json.dumps(dict(schema="hepta.pen-pair.data-entry-manifest.v1",
                files=files,passed=stage_pass),sort_keys=True,separators=(",",":"))+"\n").encode()
            need(len(mr)<=65536,"data_entry_manifest_cap")
            bio.write_new(out/"ENTRY_MANIFEST.json",mr)
            need(bio.raw_file(out/"ENTRY_MANIFEST.json",final,len(mr))==mr,"data_entry_manifest_readback")
            rp=pin(raw)
        else: rp=None
    summary=json.dumps(dict(passed=stage_pass,phase=phase,RESULT=rp,entry=record,
        science_quality_passed=result.get("quality_passed"),automatic_replay_allowed=False,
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
