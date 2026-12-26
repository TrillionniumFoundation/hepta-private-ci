"""One isolated PNPS/FENV compile, inventory and eight exact tests; original bounded Owner."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-pen-stop-readout-fpenv-282018167c22-v1")
SOURCE=ROOT/"source_v1"
START=time.monotonic()
PROFILE={"qualification":dict(H_seconds=600,work_seconds=540,final_seconds=580,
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

def admit_live8(plan,source_raw,deadline,extra,state):
    """Only consume fixed saved success; never read/re-execute a prior Cargo artifact."""
    import byte_inputs as bio
    spec=plan["actual_live8"];documents={}
    need(set(spec["files"])=={"RESULT.json","MANIFEST.json",
        "compile_continuation_binary.receipt.json","live_continuation8.receipt.json"},
        "four_fixed_original_live8_members")
    root=Path("/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1/continuation8_run_v1")
    for name,item in spec["files"].items():
        path=root/name
        need(item["path"]==str(path),"fixed_saved_live8_paths")
        p,raw,meta=bio.read_file(path,deadline,item["pin"]["bytes"],keep=True)
        need(p==item["pin"],"whole_saved_live8_member:"+name)
        extra.append(dict(path=str(path),pin=p,metadata=meta));documents[name]=json.loads(raw)
    r=documents["RESULT.json"];mf=documents["MANIFEST.json"]
    review=json.loads(source_raw["LIVE8_ROOT_REVIEW.json"])
    need(spec["publication"]=="c6011160c8454a64a9d65131624dc05f34cda8f5" and
        review["schema"]=="hepta.root.live-continuation8-actual-acceptance.v1" and
        review["mechanism_accepted"] is True and review["H"]==spec["authority_binding"]["H"],
        "actual_Root_review_and_original_H_identity")
    need(r["schema"]=="hepta.pen-continuation.execution-result.v1" and r["passed"] is True
        and r["first_error"] is None and not r["cleanup_errors"] and not r["python_cleanup"]
        and r["critic_fit_calls"]==0 and r["teacher_test_replayed"] is r["wire_tests_replayed"] is False,
        "actual_live8_pass_and_no_replayed_science")
    e=r["entry"]
    saved_before=dict(e["source_before"])
    for item in e["extra_inputs_before"]:
        need(item["path"] not in saved_before,"distinct_original_extra_inputs")
        saved_before[item["path"]]={k:item[k] for k in ("pin","metadata")}
    need(len(e["source_before"])==20 and len(e["extra_inputs_before"])==12,
        "exact_original_entry_source_and_extra_counts")
    need(e["entry_error"] is None and not e["entry_cleanup"] and
        saved_before==e["source_after"] and r["inputs_before"]==r["inputs_after"] and
        r["compiler"]["before"]==r["compiler"]["after"] and
        r["configs_before"]==r["configs_after"] and r["workspace_before"]==r["workspace_after"],
        "full_saved_parent_first_last_gates")
    base=json.loads(source_raw["BASE_PEN_PLAN.json"]);overlay=json.loads(source_raw["WORKSPACE_OVERLAY.json"])
    wanted=dict(base["workspace_after"])
    for row in overlay["files"]:
        if row["live8_parent"] is not None:
            if row["path"] in wanted: need(wanted[row["path"]]==row["live8_parent"],"unchanged_base_parent")
            wanted[row["path"]]=row["live8_parent"]
    need(len(wanted)==186 and sum(v["bytes"] for v in wanted.values())==2036676
        and wanted==r["workspace_before"],"every_actual_live8_source_pin")
    need(mf["schema"]=="hepta.pen-continuation.manifest.v1" and mf["mechanism_passed"] is True
        and mf["files"]["RESULT.json"]==spec["files"]["RESULT.json"]["pin"]
        and mf["original_science_exit_code"]==1 and mf["original_science_quality_passed"] is False
        and mf["new_quality_gain"] is r["new_quality_gain"] is None
        and r["original_science_quality_passed"] is False,"old_quality_negative_not_rewritten")
    names=("compile_continuation_binary","live_continuation8")
    need([x["name"] for x in r["commands"]]==list(names),"exact_two_saved_Original_Owners")
    for command,name in zip(r["commands"],names):
        receipt=documents[name+".receipt.json"]
        need(command["complete"] is True and command["owner_exception"] is command["validation_error"] is None
            and command["receipt"]==receipt and command["receipt_pin"]==spec["files"][name+".receipt.json"]["pin"]
            and mf["files"][name+".receipt.json"]==command["receipt_pin"],
            "full_original_command_receipt_join")
        need(receipt["returncode"]==0 and type(receipt["returncode"]) is int and
            all(receipt[k] is True for k in ("passed","started","wait_returned","waitpid_ECHILD",
                "process_group_absent")) and receipt["eof"]==dict(stdout=True,stderr=True)
            and receipt["first_error"] is receipt["cleanup_error"] is None,"closed_saved_original_Owner")
    need(r["live"]["complete"] is True and r["live"]["first_error"] is None and
        review["source_and_outer"]["workspace_files"]==186 and
        review["native_observations"]["snapshot_returns"]==120,"complete_original_live8_mechanism")
    state.update(accepted=True,publication=spec["publication"],H=review["H"],
        original_quality_passed=False,original_science_exit_code=1,parent_source_files=186,
        compile_and_live_owner_count=2,replayed_old_commands=0,reused_old_ELF=False)

def main():
    global LAST_RESULT
    need(len(sys.argv)==7 and sys.argv[1]=="--phase" and sys.argv[3]=="--source-freeze-sha256"
         and sys.argv[5]=="--authority-sha256" and sys.argv[2] in PROFILE,"fixed_stage_arguments")
    phase=sys.argv[2];limits=PROFILE[phase];work=START+limits["work_seconds"];final=START+limits["final_seconds"]
    out=ROOT/"qualification_v1"
    authority=ROOT/"transport_v1/AUTH.json"
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
         and Path(__file__).resolve()==SOURCE/"run_pnps8.py" and ROOT.resolve(strict=True)==ROOT
         and not os.path.lexists(out),"fixed_isolated_create_only_entry")
    os.umask(0o077)
    fr=boot(SOURCE/"SOURCE_FREEZE.json",65536);ar=boot(authority,262144)
    need(pin(fr)["sha256"]==sys.argv[4] and pin(ar)["sha256"]==sys.argv[6],"Root_fixed_source_AUTH_bytes")
    freeze,auth=json.loads(fr),json.loads(ar)
    need(freeze["schema"]=="hepta.pnps-fpenv.execution-freeze.v2" and
         freeze["source_root"]==str(SOURCE) and 1<=len(freeze["files"])<=40 and
         all(type(n) is str and "/" not in n and "\\" not in n and n not in (".","..","SOURCE_FREEZE.json")
             for n in freeze["files"]) and
         {p.name for p in SOURCE.iterdir()}==set(freeze["files"])|{"SOURCE_FREEZE.json"},
         "whole_flat_frozen_source_inventory")
    need(set(auth)=={"schema","approved","phase","source_freeze","source_root","output_root",
                     "limits","source_publication","prerequisites","trained_weight_stage"} and
         auth["schema"]=="hepta.pnps-fpenv.authority.v2" and auth["approved"] is True and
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
    record=dict(entry_schema="hepta.pnps-fpenv.entry.v2",phase=phase,source_freeze=pin(fr),authority=pin(ar),
        source_before=before,source_after={},entry_error=None,entry_cleanup=[],bootstrap_IO=BOOT,
        source_publication=auth["source_publication"],accepted_parent=plan["actual_live8"]["publication"])
    result=dict(passed=False,first_error=None);LAST_RESULT=result;extra=[]
    try:
        need(sys.executable=="/usr/bin/python3.14","fixed_stdlib_compile_interpreter")
        need(auth["prerequisites"]==plan["actual_live8"]["authority_binding"] and
             auth["trained_weight_stage"]==dict(heads=None,risk=None,calibration_authority=None,
                 reference_words=None,run_H=None),"fixed_actual_live8_and_no_invented_trained_stage")
        import pen_readout_build
        import pen_readout_cases
        for name in plan["loaded_modules"]:
            need(Path(sys.modules[name].__file__).resolve()==SOURCE/(name+".py"),
                 "actual_frozen_local_module:"+name)
        record["parent_admission"]={"accepted":False}
        admit_live8(plan,source_raw,work,extra,record["parent_admission"])
        base=json.loads(source_raw["BASE_PEN_PLAN.json"])
        result=pen_readout_build.compile_stage(SOURCE,out,base,source_raw,work,final,result)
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
        need(len(raw)<=6*1024**2,"pnps8_result_cap");bio.write_new(out/"RESULT.json",raw)
        need(bio.raw_file(out/"RESULT.json",final,len(raw))==raw,"pnps8_RESULT_full_readback")
        files={}
        command_names={n+"."+s for n in ("compile_pnps8_tests","pnps8_list",
            *(("pnps8_case"+str(i)) for i in range(1,9)))
            for s in ("argv.json","stdin.bin","stdout.bin","stderr.bin","receipt.json")}
        for path in sorted(out.iterdir()):
            if path.is_dir() and not path.is_symlink():
                if path.name=="execution_artifacts":
                    for child in sorted(path.iterdir()):
                        need(child.name in pen_readout_build.ARTIFACT_NAMES,"fixed_retained_manifest_member")
                        p,_,meta=bio.read_file(child,final,pen_readout_build.ARTIFACT_COPY_CAP)
                        observed=dict(path=str(child),pin=p,metadata=meta)
                        need(observed==result["execution_artifacts_after"][child.name],
                             "retained_manifest_metadata_full_join")
                        files["execution_artifacts/"+child.name]=p
                    need(len(files)<=64 and sum(r["bytes"] for r in files.values())<=96*1024**2,
                         "evidence_includes_retained_artifact")
                    continue
                need(path.name in {"workspace","vendor","cargo_home","target","tmp"},"only_owned_build_directories")
                continue
            need(path.name in command_names|{"RESULT.json"},"only_ten_original_owner_prefixes_and_result")
            cap=(6*1024**2 if path.name=="RESULT.json" else 262144 if path.name.endswith(".stdin.bin")
                else 8192 if path.name.endswith(".argv.json") else 1048576 if path.name.endswith(".receipt.json")
                else 16*1024**2 if path.name.startswith("compile_pnps8_tests.") else 1024**2)
            files[path.name]=bio.file_identity(path,final,cap)
            need(len(files)<=64 and sum(r["bytes"] for r in files.values())<=96*1024**2,"pnps8_evidence_cap")
        if stage_pass:
            need(set(files)==command_names|{"RESULT.json","execution_artifacts/wire_tests"},
                 "all_fiftytwo_original_outputs_retained")
            need(all(files[n+".stdin.bin"]==pin(b"") for n in
                ("compile_pnps8_tests","pnps8_list",*(("pnps8_case"+str(i)) for i in range(1,9)))),
                "all_ten_original_stdin_empty")
            for item in result["commands"]:
                name=item["name"]
                for key in ("stdout","stderr","receipt"):
                    need(files[name+"."+key+(".json" if key=="receipt" else ".bin")]==item[key+"_pin"],
                         "actual_Owner_full_pin_join")
        manifest=(json.dumps(dict(schema="hepta.pnps-fpenv.manifest.v2",files=files,
            mechanism_passed=stage_pass,original_science_quality_passed=result["original_science_quality_passed"],
            original_science_exit_code=record.get("parent_admission",{}).get("original_science_exit_code"),
            new_quality_gain=None),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(manifest)<=65536,"pnps8_manifest_cap")
        bio.write_new(out/"MANIFEST.json",manifest)
        need(bio.raw_file(out/"MANIFEST.json",final,65536)==manifest,"pnps8_manifest_readback")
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
