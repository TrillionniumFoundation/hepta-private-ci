"""Fixed48 isolated two builds, list, four lifecycle cases and fit0 parity; original bounded Owner."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-pen-anchor48-qualification-282018167c22-v1")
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

def admit_fpenv(plan,source_raw,deadline,extra,state):
    """Consume the qualified parent records only; do not run its old sixteen tests or ELF."""
    import byte_inputs as bio
    spec=plan["actual_fpenv"];documents={}
    need(spec["publication"]=="b6b3d89282ad067965037895f76b677b40e3f3f5"
        and set(spec["files"])=={"RESULT.json","MANIFEST.json"},"fixed_actual_FENV_parent")
    root=Path("/home/qian-qi/.cache/ndu-pen-stop-readout-fpenv-282018167c22-v1/qualification_v1")
    for name,item in spec["files"].items():
        path=root/name
        need(item["path"]==str(path),"fixed_parent_actual_path")
        p,raw,meta=bio.read_file(path,deadline,item["pin"]["bytes"],keep=True)
        need(p==item["pin"],"whole_qualified_FENV_member")
        extra.append(dict(path=str(path),pin=p,metadata=meta));documents[name]=json.loads(raw)
    r=documents["RESULT.json"];mf=documents["MANIFEST.json"]
    closed(spec["authority_binding"]["H"],0)
    need(r["schema"]=="hepta.pnps-fpenv.execution-result.v2" and r["passed"] is True
        and r["first_error"] is None and not r["cleanup_errors"] and not r["python_cleanup"]
        and r["expected_cases"]==r["passed_cases"]==8 and r["critic_fit_calls"]==0
        and r["wire_tests_replayed"] is r["teacher_test_replayed"] is False,
        "actual_parent_closed_without_old_science_replay")
    e=r["entry"];before=dict(e["source_before"])
    need(len(before)==19 and len(e["extra_inputs_before"])==4,"qualified_parent_23_inputs")
    for item in e["extra_inputs_before"]:
        need(item["path"] not in before,"unique_parent_input")
        before[item["path"]]={k:item[k] for k in ("pin","metadata")}
    need(e["entry_error"] is None and not e["entry_cleanup"]
        and e["source_after"]==before and r["inputs_before"]==r["inputs_after"]
        and r["compiler"]["before"]==r["compiler"]["after"]
        and r["configs_before"]==r["configs_after"],"all_parent_first_last_gates")
    old_overlay=json.loads(source_raw["WORKSPACE_OVERLAY.json"])
    need(r["workspace_before"]==r["workspace_after"]==old_overlay["workspace_after"]
        and len(r["workspace_before"])==192
        and sum(p["bytes"] for p in r["workspace_before"].values())==2101739,
        "exact_qualified_192_file_parent")
    need(mf["schema"]=="hepta.pnps-fpenv.manifest.v2" and mf["mechanism_passed"] is True
        and mf["files"]["RESULT.json"]==spec["files"]["RESULT.json"]["pin"]
        and mf["original_science_exit_code"]==1
        and mf["original_science_quality_passed"] is r["original_science_quality_passed"] is False
        and mf["new_quality_gain"] is r["new_quality_gain"] is None,"original_negative_quality_preserved")
    expected=["compile_pnps8_tests","pnps8_list"]+["pnps8_case"+str(i) for i in range(1,9)]
    need([c["name"] for c in r["commands"]]==expected,"exact_ten_parent_Owners")
    for c in r["commands"]:
        receipt=c["receipt"]
        raw=(json.dumps(receipt,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(raw)<=1048576 and c["complete"] is True
            and c["owner_exception"] is c["validation_error"] is None
            and pin(raw)==c["receipt_pin"]==mf["files"][c["name"]+".receipt.json"],
            "full_saved_parent_receipt_canonical_join")
        need(receipt["returncode"]==0 and type(receipt["returncode"]) is int
            and all(receipt[k] is True for k in ("passed","started","wait_returned","waitpid_ECHILD","process_group_absent"))
            and receipt["eof"]==dict(stdout=True,stderr=True)
            and receipt["first_error"] is receipt["cleanup_error"] is None,"ten_closed_parent_Owners")
        for stream in ("stdout","stderr"):
            need(c[stream+"_pin"]==mf["files"][c["name"]+"."+stream+".bin"],"saved_parent_stream_pin_join")
    q=r["qualification"]
    need(q["complete"] is True and q["passed_cases"]==8 and len(q["cases"])==8
        and all(c["passed"] is True and c["first_error"] is None for c in q["cases"])
        and sum(c["word_pairs"] for c in q["cases"])==192
        and len(q["records"])==33 and all(x["accepted"] is True for x in q["records"]),
        "qualified_eight_cases_and_192_pairs")
    state.update(accepted=True,publication=spec["publication"],H=spec["authority_binding"]["H"],
        original_quality_passed=False,original_science_exit_code=1,parent_source_files=192,
        parent_Owner_count=10,parent_cases=8,parent_word_pairs=192,replayed_old_commands=0,reused_old_ELF=False)

def main():
    global LAST_RESULT
    need(len(sys.argv)==7 and sys.argv[1]=="--phase" and sys.argv[3]=="--source-freeze-sha256"
         and sys.argv[5]=="--authority-sha256" and sys.argv[2] in PROFILE,"fixed_stage_arguments")
    phase=sys.argv[2];limits=PROFILE[phase];work=START+limits["work_seconds"];final=START+limits["final_seconds"]
    out=ROOT/"qualification_v1"
    authority=ROOT/"transport_v1/AUTH.json"
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
         and Path(__file__).resolve()==SOURCE/"run_anchor48.py" and ROOT.resolve(strict=True)==ROOT
         and not os.path.lexists(out),"fixed_isolated_create_only_entry")
    os.umask(0o077)
    fr=boot(SOURCE/"SOURCE_FREEZE.json",65536);ar=boot(authority,262144)
    need(pin(fr)["sha256"]==sys.argv[4] and pin(ar)["sha256"]==sys.argv[6],"Root_fixed_source_AUTH_bytes")
    freeze,auth=json.loads(fr),json.loads(ar)
    need(freeze["schema"]=="hepta.pen-anchor48.execution-freeze.v1" and
         freeze["source_root"]==str(SOURCE) and 1<=len(freeze["files"])<=40 and
         all(type(n) is str and "/" not in n and "\\" not in n and n not in (".","..","SOURCE_FREEZE.json")
             for n in freeze["files"]) and
         {p.name for p in SOURCE.iterdir()}==set(freeze["files"])|{"SOURCE_FREEZE.json"},
         "whole_flat_frozen_source_inventory")
    need(set(auth)=={"schema","approved","phase","source_freeze","source_root","output_root",
                     "limits","source_publication","prerequisites","trained_weight_stage"} and
         auth["schema"]=="hepta.pen-anchor48.authority.v1" and auth["approved"] is True and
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
    record=dict(entry_schema="hepta.pen-anchor48.entry.v1",phase=phase,source_freeze=pin(fr),authority=pin(ar),
        source_before=before,source_after={},entry_error=None,entry_cleanup=[],bootstrap_IO=BOOT,
        source_publication=auth["source_publication"],accepted_parent=plan["actual_fpenv"]["publication"])
    result=dict(passed=False,first_error=None);LAST_RESULT=result;extra=[]
    try:
        need(sys.executable=="/usr/bin/python3.14","fixed_stdlib_compile_interpreter")
        need(auth["prerequisites"]==plan["actual_fpenv"]["authority_binding"] and
             auth["trained_weight_stage"]==plan["trained_parity"],"fixed_parent_and_actual_fit0_parity")
        import pen_readout_build
        import pen_readout_cases
        import pen_anchor48_cases
        for name in plan["loaded_modules"]:
            need(Path(sys.modules[name].__file__).resolve()==SOURCE/(name+".py"),
                 "actual_frozen_local_module:"+name)
        record["parent_admission"]={"accepted":False}
        admit_fpenv(plan,source_raw,work,extra,record["parent_admission"])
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
        need(len(raw)<=6*1024**2,"anchor48_result_cap");bio.write_new(out/"RESULT.json",raw)
        need(bio.raw_file(out/"RESULT.json",final,len(raw))==raw,"anchor48_RESULT_full_readback")
        files={}
        names=("compile_anchor48_binary","compile_anchor48_tests","anchor48_list",
               "anchor48_case1","anchor48_case2","anchor48_case3","anchor48_case4","anchor48_parity")
        command_names={n+"."+suffix for n in names
            for suffix in ("argv.json","stdin.bin","stdout.bin","stderr.bin","receipt.json")}
        checkpoint_names={root+"/"+name for root in (
            "anchor48_cases/head_failure","anchor48_cases/success",
            "anchor48_cases/persistence_failure","anchor48_parity")
            for name in ("BASELINE.pending.json","BASELINE.json")}
        observed_checkpoints=pen_anchor48_cases.checkpoint_files(out,final)
        need(observed_checkpoints==result["checkpoint_files_after"],"checkpoint_full_manifest_join")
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
                elif path.name in {"anchor48_cases","anchor48_parity"}:
                    for name,item in observed_checkpoints.items():
                        if name.startswith(path.name+"/"):
                            need(name in checkpoint_names,"fixed_checkpoint_manifest_member")
                            files[name]=item["pin"]
                else:
                    need(path.name in {"workspace","vendor","cargo_home","target","tmp"},
                         "only_owned_build_directories")
                need(len(files)<=64 and sum(p["bytes"] for p in files.values())<=96*1024**2,
                     "bounded_evidence_including_artifacts_and_checkpoints")
                continue
            need(path.name in command_names|{"RESULT.json"},"only_eight_original_owner_prefixes_and_result")
            cap=(6*1024**2 if path.name=="RESULT.json" else 262144 if path.name.endswith(".stdin.bin")
                else 8192 if path.name.endswith(".argv.json") else 1048576 if path.name.endswith(".receipt.json")
                else 16*1024**2 if path.name.startswith(("compile_anchor48_binary.","compile_anchor48_tests."))
                else 1024**2)
            files[path.name]=bio.file_identity(path,final,cap)
            need(len(files)<=64 and sum(p["bytes"] for p in files.values())<=96*1024**2,"anchor48_evidence_cap")
        if stage_pass:
            need(set(files)==command_names|checkpoint_names|{"RESULT.json",
                "execution_artifacts/inference","execution_artifacts/wire_tests"},
                "all_fiftyone_outputs_retained")
            need(all(files[n+".stdin.bin"]==pin(b"") for n in names[:-1])
                and files["anchor48_parity.stdin.bin"]==result["qualification"]["parity"]["stdin_pin"],
                "seven_empty_stdin_and_one_actual_trained_packet")
            for item in result["commands"]:
                name=item["name"]
                need(pin((json.dumps(item["receipt"],sort_keys=True,separators=(",",":"),
                    allow_nan=False)+"\n").encode())==item["receipt_pin"],"immutable_returned_receipt_snapshot")
                for key in ("stdout","stderr","receipt"):
                    need(files[name+"."+key+(".json" if key=="receipt" else ".bin")]==item[key+"_pin"],
                         "actual_Owner_full_pin_join")
        manifest=(json.dumps(dict(schema="hepta.pen-anchor48.manifest.v1",files=files,
            mechanism_passed=stage_pass,original_science_quality_passed=result["original_science_quality_passed"],
            original_science_exit_code=record.get("parent_admission",{}).get("original_science_exit_code"),
            new_quality_gain=None),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(manifest)<=65536,"anchor48_manifest_cap")
        bio.write_new(out/"MANIFEST.json",manifest)
        need(bio.raw_file(out/"MANIFEST.json",final,65536)==manifest,"anchor48_manifest_readback")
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
