"""One corrected saved pair256 parity on the already retained original ELF; no compile or test replay."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-pen-anchor48-qualification-282018167c22-v1")
SOURCE=ROOT/"parity_source_v2"
PARENT=ROOT/"qualification_v1"
START=time.monotonic()
PROFILE={"parity":dict(H_seconds=300,work_seconds=240,final_seconds=280,
    memory_bytes=2147483648,cpu_percent=200)}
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

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def old_read(path,wanted,deadline,before,*,keep=False):
    import byte_inputs as bio
    p,raw,meta=bio.read_file(path,deadline,max(1,wanted["bytes"]),keep=keep)
    need(p==wanted,"full_fixed_previous_input:"+str(path))
    item=dict(pin=p,metadata=meta)
    need(str(path) not in before or before[str(path)]==item,"same_repeated_input_identity")
    before[str(path)]=item
    return raw

def owner_closed(receipt,expected):
    need(receipt["returncode"]==expected and type(receipt["returncode"]) is int and
        all(receipt[k] is True for k in ("started","wait_returned","waitpid_ECHILD","process_group_absent"))
        and receipt["eof"]==dict(stdout=True,stderr=True) and receipt["cleanup_error"] is None,
        "retained_original_closed_Owner")
    if expected==0:
        need(receipt["passed"] is True and receipt["first_error"] is None,"retained_successful_Owner")
    else:
        need(receipt["passed"] is False and receipt["first_error"]==
            dict(type="RuntimeError",message="child_exit_nonzero"),"retained_failed_parity_is_not_success")

def admit_parent(plan,auth,deadline,before,state):
    import pen_anchor48_cases as cases
    wanted=plan["parent_actual"]
    need(wanted["publication"]=="a7e334f447bd28407181782083f82fdbb6dc918e"
        and auth["prior_first_seven_and_artifacts_reviewed"] is True,
        "Root_accepted_complete_old_evidence")
    closed(auth["prior_H"],1)
    need(auth["prior_H"]==wanted["H"],"same_failed_H_identity")
    documents={}
    for name in ("RESULT.json","MANIFEST.json"):
        item=wanted["files"][name]
        need(item["path"]==str(PARENT/name),"fixed_previous_result_path")
        documents[name]=cases.parse(old_read(PARENT/name,item["pin"],deadline,before,keep=True))
    r,m=documents["RESULT.json"],documents["MANIFEST.json"]
    need(r["schema"]=="hepta.pen-anchor48.execution-result.v1" and r["passed"] is False
        and r["first_error"]==dict(type="RuntimeError",message="actual_expected_exit")
        and not r["cleanup_errors"] and not r["python_cleanup"]
        and r["passed_cases"]==r["expected_cases"]==4 and
        r["original_science_quality_passed"] is False and r["new_quality_gain"] is None,
        "retain_original_failure_and_four_passed_cases")
    need(m["schema"]=="hepta.pen-anchor48.manifest.v1" and m["mechanism_passed"] is False
        and m["original_science_quality_passed"] is False and m["original_science_exit_code"]==1
        and m["new_quality_gain"] is None
        and len(m["files"])==51 and
        m["files"]["RESULT.json"]==wanted["files"]["RESULT.json"]["pin"],
        "whole_failed_parent_manifest")
    names=["compile_anchor48_binary","compile_anchor48_tests","anchor48_list"]+[
        "anchor48_case"+str(i) for i in range(1,5)]+["anchor48_parity"]
    need([c["name"] for c in r["commands"]]==names,"exact_original_eight_commands")
    for i,c in enumerate(r["commands"]):
        expected=0 if i<7 else 1;owner_closed(c["receipt"],expected)
        need(c["receipt_pin"]==pin(canonical(c["receipt"]))==m["files"][c["name"]+".receipt.json"],
            "full_original_receipt_join")
        if i<7:
            need(c["complete"] is True and c["validation_error"] is c["owner_exception"] is None,
                "original_first_seven_accepted")
        else:
            need(c["complete"] is False and c["validation_error"]==
                dict(type="RuntimeError",message="actual_expected_exit"),"old_parity_failure_retained")
        for stream in ("stdout","stderr"):
            need(c[stream+"_pin"]==m["files"][c["name"]+"."+stream+".bin"],"old_stream_manifest_join")
    q=r["qualification"]
    need(q["passed_cases"]==4 and len(q["cases"])==4 and
        all(x["passed"] is True for x in q["cases"]) and q["old_tests_run"]==0,
        "four_new_cases_retained_without_replay")
    e=r["entry"];bound=dict(e["source_before"])
    for item in e["extra_inputs_before"]:
        need(item["path"] not in bound,"unique_previous_source_or_parent_input")
        bound[item["path"]]={k:item[k] for k in ("pin","metadata")}
    need(e["entry_error"] is None and not e["entry_cleanup"] and e["source_after"]==bound,
        "original_entry_full_source_close")
    need(r["inputs_before"]==r["inputs_after"] and r["compiler"]["before"]==r["compiler"]["after"]
        and r["workspace_before"]==r["workspace_after"] and
        len(r["workspace_before"])==196 and sum(v["bytes"] for v in r["workspace_before"].values())==2136696,
        "original_full_input_and_workspace_close")
    parent_checkpoints=cases.checkpoint_files(PARENT,deadline)
    need(parent_checkpoints==r["checkpoint_files_after"],"retained_old_checkpoint_full_join")
    regular={n:p for n,p in m["files"].items() if n not in parent_checkpoints}
    need(len(regular)==43 and set(regular)=={n+"."+tail for n in names for tail in
        ("argv.json","stdin.bin","stdout.bin","stderr.bin","receipt.json")}|
        {"RESULT.json","execution_artifacts/inference","execution_artifacts/wire_tests"},
        "only_fixed_parent_43_regular_and_8_checkpoint_files")
    for name,p in regular.items():
        old_read(PARENT/name,p,deadline,before)
    need(r["execution_artifacts_after"]=={
        k:{f:r["artifacts"][k]["execution_artifact"][f] for f in ("path","pin","metadata")}
        for k in ("inference","wire_tests")},"retained_artifacts_same_original_copy")
    for key,expected in plan["retained_artifacts"].items():
        item=r["execution_artifacts_after"][key]
        need(set(expected)=={"path","pin"} and {f:item[f] for f in ("path","pin")}==expected
            and before[item["path"]]=={f:item[f] for f in ("pin","metadata")}
            and item["metadata"][5]==1 and item["metadata"][2]&0o7777==0o755,
            "exact_original_independent_executable")
    need(r["parity_inputs_before"]==r["parity_inputs_after"],"original_model_and_HEADS_close")
    state.update(accepted=True,publication=wanted["publication"],H=auth["prior_H"],
        original_commands=8,first_seven_returned_zero=True,original_parity_returncode=1,
        accepted_cases=4,regular_files=43,checkpoint_files=parent_checkpoints,
        old_quality_passed=False,new_quality_gain=None)
    return r

def main():
    global LAST_RESULT
    need(len(sys.argv)==7 and sys.argv[1]=="--phase" and sys.argv[2]=="parity"
        and sys.argv[3]=="--source-freeze-sha256" and sys.argv[5]=="--authority-sha256",
        "fixed_one_parity_arguments")
    limits=PROFILE["parity"];work=START+limits["work_seconds"];final=START+limits["final_seconds"]
    out=ROOT/"parity_run_v2";authority=ROOT/"AUTH_parity_v2.json"
    need(__debug__ and sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
        and Path(__file__).resolve()==SOURCE/"run_anchor48_parity.py"
        and ROOT.resolve(strict=True)==ROOT and not os.path.lexists(out),
        "isolated_create_only_new_parity_output")
    os.umask(0o077)
    fr=boot(SOURCE/"SOURCE_FREEZE.json",65536);ar=boot(authority,262144)
    need(pin(fr)["sha256"]==sys.argv[4] and pin(ar)["sha256"]==sys.argv[6],"fixed_current_source_and_AUTH")
    freeze,auth=json.loads(fr),json.loads(ar)
    need(freeze["schema"]=="hepta.pen-anchor48.parity-freeze.v2"
        and freeze["source_root"]==str(SOURCE) and 1<=len(freeze["files"])<=20
        and all(type(n) is str and "/" not in n and "\\" not in n and
            n not in (".","..","SOURCE_FREEZE.json") for n in freeze["files"])
        and {p.name for p in SOURCE.iterdir()}==set(freeze["files"])|{"SOURCE_FREEZE.json"},
        "complete_flat_new_source")
    need(set(auth)=={"schema","approved","phase","source_freeze","source_root","output_root",
        "limits","source_publication","prior_H","prior_first_seven_and_artifacts_reviewed",
        "reference_review_complete"} and auth["schema"]=="hepta.pen-anchor48.parity-authority.v2"
        and auth["approved"] is auth["reference_review_complete"] is True
        and auth["phase"]=="parity" and auth["source_freeze"]==pin(fr)
        and auth["source_root"]==str(SOURCE) and auth["output_root"]==str(out) and
        auth["limits"]==limits and type(auth["source_publication"]) is str and
        len(auth["source_publication"])==40 and set(auth["source_publication"])<=set("0123456789abcdef"),
        "Root_only_one_current_parity_authority")
    need(freeze["files"]["byte_inputs.py"]==BYTE_PIN and freeze["files"]["owned_command.py"]==OWNER_PIN,
        "original_byte_reader_and_Owner_unmodified")
    need(pin(boot(SOURCE/"byte_inputs.py",65536))==BYTE_PIN,"reader_preimport_pin")
    sys.path.insert(0,str(SOURCE));bio=importlib.import_module("byte_inputs")
    bio.WRITE_CAP=16*1024**2
    source_before={};raw={}
    for name,expected in freeze["files"].items():
        raw[name]=old_read(SOURCE/name,expected,work,source_before,keep=True)
    for path,data in ((SOURCE/"SOURCE_FREEZE.json",fr),(authority,ar)):
        need(old_read(path,pin(data),work,source_before,keep=True)==data,"source_AUTH_complete_join")
    plan=json.loads(raw["EXECUTION_PLAN.json"])
    need(plan["source_root"]==str(SOURCE) and plan["output_root"]==str(out)
        and plan["profiles"]==PROFILE and set(plan["source_names"])==set(freeze["files"])
        and plan["source_core"]=={n:freeze["files"][n] for n in plan["source_core"]},
        "exact_source_bound_parity_plan")
    need(sys.executable=="/usr/bin/python3.14","same_stdlib_interpreter")
    import build_profile
    import pen_prepare
    import pen_checks
    import pen_anchor48_cases as cases
    import worker_checks as checks
    for name in plan["loaded_modules"]:
        need(Path(sys.modules[name].__file__).resolve()==SOURCE/(name+".py"),"fixed_local_module:"+name)
    out.mkdir(mode=0o700);pen_prepare.sync_dir(ROOT)
    meter=pen_checks.Meter(out);meter.aggregate_limit=32*1024**2
    result=dict(schema="hepta.pen-anchor48.parity-result.v2",passed=False,first_error=None,cleanup_errors=[],
        source_before=source_before,source_after={},inputs_before={},inputs_after={},
        parent_admission={"accepted":False},compiler={},workspace_before=None,workspace_after=None,
        qualification={},parity_inputs_before={},parity_inputs_after={},commands=[],
        checkpoint_files_after={},new_compile_calls=0,old_test_replays=0,new_exact_cases=0,
        expected_new_commands=1,original_H_exit_code=1,original_quality_passed=False,
        complete_physical_cost_passed=None,new_quality_gain=None,delivery_committed=None,
        automatic_replay_allowed=False)
    LAST_RESULT=result;parent=None
    def close(label,fn):
        try: fn()
        except BaseException as exc:
            result["cleanup_errors"].append(dict(stage=label,type=type(exc).__name__,message=str(exc)[:2000]))
    try:
        need(not checks.OBSERVED and not checks.RESERVATIONS,"fresh_original_Owner_observations")
        parent=admit_parent(plan,auth,work,result["inputs_before"],result["parent_admission"])
        need(len(parent["inputs_before"])==31,"original_external_input_count")
        for path,item in parent["inputs_before"].items():
            old_read(Path(path),item["pin"],work,result["inputs_before"])
            need(result["inputs_before"][path]==item,"fresh_original_external_metadata")
        for path,item in parent["parity_inputs_after"].items():
            old_read(Path(path),item["pin"],work,result["inputs_before"])
            need(result["inputs_before"][path]==item,"same_saved_model_and_HEADS_metadata")
        current=build_profile.snapshot(work);result["compiler"]["before"]=current
        need(current==parent["compiler"]["before"],"fresh_whole_original_compiler_runtime_identity")
        workspace=PARENT/"workspace"
        result["workspace_before"]=bio.tree_identities(workspace,parent["workspace_before"],work)
        need(result["workspace_before"]==parent["workspace_before"],"same_original_196_source_tree")
        tmp=out/"tmp";tmp.mkdir(mode=0o700);pen_prepare.sync_dir(out)
        env=dict(parent["environment"],TMPDIR=str(tmp))
        result["environment"]=env
        result["environment_delta"]={"TMPDIR":dict(old=parent["environment"]["TMPDIR"],new=str(tmp))}
        meter.sample(out,work,strict=True)
        cases.run(parent["artifacts"],workspace,env,out,work,meter,result["qualification"],
            plan["trained_parity"],raw["SAVED_PARITY_PAIR256.json"],result["parity_inputs_before"])
        need(result["parity_inputs_before"]==parent["parity_inputs_after"],
            "actual_packet_model_and_HEADS_match_parent_identity")
        need(len(checks.OBSERVED)==1 and checks.OBSERVED[0]["complete"] is True,
            "one_complete_original_Owner_only")
        result["passed"]=True
    except BaseException as exc:
        result["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])
    def after_inputs(before,after):
        for path,item in before.items():
            p,_,meta=bio.read_file(Path(path),final,max(1,item["pin"]["bytes"]))
            after[path]=dict(pin=p,metadata=meta)
            need(after[path]==item,"whole_first_last:"+path)
    close("source_after",lambda:after_inputs(source_before,result["source_after"]))
    close("inputs_after",lambda:after_inputs(result["inputs_before"],result["inputs_after"]))
    close("parity_inputs_after",lambda:after_inputs(result["parity_inputs_before"],result["parity_inputs_after"]))
    if parent is not None:
        def profile_after():
            current=build_profile.snapshot(final);result["compiler"]["after"]=current
            need(current==result["compiler"]["before"],"complete_runtime_first_last")
        close("compiler_after",profile_after)
        def workspace_after():
            result["workspace_after"]=bio.tree_identities(PARENT/"workspace",parent["workspace_before"],final)
            need(result["workspace_after"]==result["workspace_before"],"whole_original_workspace_unchanged")
        close("workspace_after",workspace_after)
        def checkpoints_before_after():
            current=cases.checkpoint_files(PARENT,final)
            need(current==result["parent_admission"]["checkpoint_files"],"original_checkpoint_first_last")
            result["parent_admission"]["checkpoint_files_after"]=current
        close("original_checkpoints_after",checkpoints_before_after)
    def new_checkpoints_after():
        current=cases.checkpoint_files(out,final);result["checkpoint_files_after"]=current
        if result["qualification"].get("complete") is True:
            need(current==result["qualification"]["checkpoint_files"],"new_checkpoint_full_join")
    close("new_checkpoints_after",new_checkpoints_after)
    def tmp_after():
        p=out/"tmp"
        if p.exists():
            need(p.resolve(strict=True)==p and p.is_dir() and not list(p.iterdir()),"new_private_tmp_empty")
    close("tmp_after",tmp_after)
    close("disk_after",lambda:meter.sample(out,final,strict=True))
    result.update(commands=list(checks.OBSERVED),stdout_reservations=list(checks.RESERVATIONS),
        IO=dict(bio.IO),python_cleanup=list(bio.CLEANUP),disk=meter.report(),
        source_publication=auth["source_publication"],source_freeze=pin(fr),authority=pin(ar))
    result["passed"]=result["passed"] and not result["cleanup_errors"] and not bio.CLEANUP
    data=canonical(result);need(len(data)<=6*1024**2,"parity_result_cap")
    bio.write_new(out/"RESULT.json",data)
    need(bio.raw_file(out/"RESULT.json",final,len(data))==data,"RESULT_full_fsync_readback")
    files={};allowed={"anchor48_parity."+tail for tail in
        ("argv.json","stdin.bin","stdout.bin","stderr.bin","receipt.json")}|{"RESULT.json"}
    observed_checkpoints=cases.checkpoint_files(out,final)
    need(observed_checkpoints==result["checkpoint_files_after"],"checkpoint_manifest_full_join")
    for p in sorted(out.iterdir()):
        if p.is_dir() and not p.is_symlink():
            need(p.name in ("tmp","anchor48_parity"),"only_fixed_new_subdirectories")
            if p.name=="tmp":need(not list(p.iterdir()),"empty_tmp_manifest")
            continue
        need(p.name in allowed,"only_one_command_and_result")
        cap=(6*1024**2 if p.name=="RESULT.json" else 262144 if p.name.endswith(".stdin.bin")
            else 8192 if p.name.endswith(".argv.json") else 1024**2)
        files[p.name]=bio.file_identity(p,final,cap)
    for name,item in observed_checkpoints.items():
        need(name in {"anchor48_parity/BASELINE.pending.json","anchor48_parity/BASELINE.json"},
            "fixed_two_baseline_names")
        files[name]=item["pin"]
    need(len(files)<=8 and sum(p["bytes"] for p in files.values())<=10*1024**2,"bounded_parity_evidence")
    if result["passed"]:
        need(set(files)==allowed|{"anchor48_parity/BASELINE.pending.json","anchor48_parity/BASELINE.json"},
            "all_eight_parity_outputs")
        c=checks.OBSERVED[0]
        need(pin(canonical(c["receipt"]))==c["receipt_pin"] and
            files["anchor48_parity.stdin.bin"]==result["qualification"]["parity"]["stdin_pin"],
            "immutable_owner_receipt_and_actual_packet")
        for key in ("stdout","stderr","receipt"):
            need(files["anchor48_parity."+key+(".json" if key=="receipt" else ".bin")]==c[key+"_pin"],
                "full_original_Owner_evidence")
    mf=canonical(dict(schema="hepta.pen-anchor48.parity-manifest.v2",files=files,
        mechanism_passed=result["passed"],original_H_exit_code=1,original_quality_passed=False,
        new_compile_calls=0,old_test_replays=0,new_exact_cases=0,new_quality_gain=None))
    need(len(mf)<=65536,"small_fixed_manifest")
    bio.write_new(out/"MANIFEST.json",mf)
    need(bio.raw_file(out/"MANIFEST.json",final,len(mf))==mf,"manifest_full_readback")
    need(not bio.CLEANUP,"no_late_IO_cleanup")
    print(json.dumps(dict(passed=result["passed"],RESULT=pin(data),MANIFEST=pin(mf),
        original_H_exit_code=1,original_quality_passed=False,new_commands=len(checks.OBSERVED),
        automatic_replay_allowed=False,elapsed_seconds=time.monotonic()-START),sort_keys=True),flush=True)
    return 0 if result["passed"] else 1
if __name__=="__main__":
    try: raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(passed=False,late_error=dict(type=type(exc).__name__,message=str(exc)[:2000]),
            first_error=LAST_RESULT.get("first_error"),automatic_replay_allowed=False),sort_keys=True),flush=True)
        raise SystemExit(1)
