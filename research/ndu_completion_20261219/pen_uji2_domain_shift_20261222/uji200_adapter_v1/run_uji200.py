"""Fixed UJI200: original Owner, all outputs before labels, saved exact same-mu assessment."""
from pathlib import Path
from hashlib import sha256
import importlib
import json
import os
import re
import stat
import sys
import time

ROOT=Path("/home/qian-qi/.cache/ndu-pen-uji2-domain-282018167c22-v1")
SOURCE=ROOT/"fixed48_source_v1"
OUTPUT=ROOT/"fixed48_run_v1"
AUTH=ROOT/"AUTH_fixed48_v1.json"
START=time.monotonic()
LIMITS=dict(H_seconds=600,work_seconds=540,final_seconds=580,
    memory_bytes=8589934592,cpu_percent=200)
BYTE_PIN=dict(bytes=9535,sha256="f7ff52c473a76eec30cf4257b710239d45bb812e130544c3ecc0606e4583e757")
OWNER_PIN=dict(bytes=10535,sha256="3c367989a3344b7870ff00065ca9ae222977f16e5e3ffac1fce3787bf2302c1e")
GLOBAL_CAPS={"RESULT.json":16777216,"COMPARISON.json":4194304,"WRITERS.json":65536,
    "MANIFEST.json":1048576,"PREDICTIONS.json":1048576,"OUTPUTS_COMPLETE.json":262144,
    "RUNTIME.json":2097152}
TAIL_CAPS={"argv.json":8192,"stdin.bin":262144,"stdout.bin":262144,
    "stderr.bin":65536,"receipt.json":1048576}
EVIDENCE_CAP=536870912
BOOT=dict(reads=0,returned_bytes=0)
LAST={}

def need(ok,why):
    if not ok: raise ValueError(why)
def pin(raw): return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode("ascii")
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def boot(path,cap):
    need(time.monotonic()<START+30 and BOOT["reads"]<4,"bounded_original_bootstrap")
    st=path.lstat()
    need(path.resolve(strict=True)==path and stat.S_ISREG(st.st_mode) and st.st_nlink==1
        and 0<=st.st_size<=cap,"ordinary_small_bootstrap")
    BOOT["reads"]+=1
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as stream:
        need(stamp(os.fstat(stream.fileno()))==stamp(st),"bootstrap_open")
        raw=stream.read(st.st_size+1);BOOT["returned_bytes"]+=len(raw)
        need(len(raw)==st.st_size and stamp(os.fstat(stream.fileno()))==stamp(st)==stamp(path.lstat()),
            "whole_stable_bootstrap")
    return raw

def source_read(bio,path,wanted,deadline,before,keep=False):
    actual,raw,meta=bio.read_file(path,deadline,max(1,wanted["bytes"]),keep=keep)
    observed=dict(pin=actual,metadata=meta)
    need(str(path) not in before or before[str(path)]==observed,"repeated_source_identity")
    before[str(path)]=observed
    need(actual==wanted,"full_frozen_source:"+str(path))
    return raw

def summary_command(item):
    r=item.get("receipt")
    fields=("passed","returncode","started","wait_returned","waitpid_ECHILD","process_group_absent",
        "eof","first_error","cleanup_error","elapsed_ns_before_receipt",
        "observed_bytes","retained_log_bytes","observed_sha256")
    return dict(name=item["name"],expected_exit=item["expected_exit"],complete=item["complete"],
        owner_exception=item["owner_exception"],validation_error=item["validation_error"],
        receipt_pin=item["receipt_pin"],stdout_pin=item["stdout_pin"],stderr_pin=item["stderr_pin"],
        lifecycle=None if r is None else {k:r[k] for k in fields},
        full_receipt_retained_separately=True)

def output_inventory(bio,anchor,result,deadline,complete,state):
    """Fixed names only; partial files remain, no unlink, repair, or reconstructed output."""
    files,checkpoints={},{}
    work=dict(directories=0,regular_files=0,logical_files=0,logical_bytes=0)
    state.update(files=files,checkpoint_files=checkpoints,work=work,complete=False)
    def directory(p):
        before=p.lstat()
        need(p.resolve(strict=True)==p and stat.S_ISDIR(before.st_mode) and
            stat.S_IMODE(before.st_mode)==0o700 and before.st_uid==os.getuid(),
            "private_fixed_output_directory")
        work["directories"]+=1
        need(work["directories"]<=403,"fixed_output_directory_cap")
        return stamp(before)
    def regular(path,name,cap,expected=None):
        p,_,meta=bio.read_file(path,deadline,cap)
        need(stat.S_IMODE(meta[2])==0o600 and meta[3]==os.getuid(),"private_owned_output_file")
        item=dict(pin=p,metadata=meta);files[name]=item
        if expected is not None:need(item==expected,"immutable_output_full_join:"+name)
        work["regular_files"]+=1;work["logical_files"]+=1;work["logical_bytes"]+=p["bytes"]
        need(work["logical_files"]<=2048 and work["logical_bytes"]<=EVIDENCE_CAP,"all_actual_evidence_caps")
    top=directory(OUTPUT);names=set()
    with os.scandir(OUTPUT) as entries:
        for item in entries:
            bio.check_time(deadline);need(item.name not in names,"unique_top_output")
            names.add(item.name)
    need(names<=set(GLOBAL_CAPS)|{"tmp","rows"},"only_fixed_output_names")
    for name in sorted(names&set(GLOBAL_CAPS)):
        expected=result["writes"]["complete"].get(name)
        regular(OUTPUT/name,name,GLOBAL_CAPS[name],expected)
    if "tmp" in names:
        d=directory(OUTPUT/"tmp")
        with os.scandir(OUTPUT/"tmp") as entries:need(next(entries,None) is None,"private_tmp_empty")
        need(stamp((OUTPUT/"tmp").lstat())==d,"stable_empty_tmp")
    if "rows" in names:
        roots=OUTPUT/"rows";parent=directory(roots);seen=set()
        with os.scandir(roots) as entries:
            for item in entries:
                bio.check_time(deadline)
                need(re.fullmatch(r"[0-9]{3}",item.name) is not None and int(item.name)<200
                    and item.name not in seen,"fixed_row_directory_name")
                seen.add(item.name)
        if complete:need(seen=={f"{i:03d}" for i in range(200)},"all_200_row_directories")
        for name in sorted(seen):
            i=int(name);rowroot=roots/name;before=directory(rowroot);found=set()
            command=f"uji200_{i:03d}";allowed={command+"."+x for x in TAIL_CAPS}|{"ROW.json","anchor48_parity"}
            with os.scandir(rowroot) as entries:
                for item in entries:
                    bio.check_time(deadline);need(item.name in allowed and item.name not in found,
                        "only_original_Owner_ROW_checkpoint_names")
                    found.add(item.name)
            if complete:need(found==allowed,"whole_eight_named_pair_evidence")
            row=result["execution"].get("rows",[{}]*200)[i]
            for filename in sorted(found-{"anchor48_parity"}):
                rel=f"rows/{name}/{filename}"
                cap=65536 if filename=="ROW.json" else TAIL_CAPS[filename[len(command)+1:]]
                expected=result["writes"]["complete"].get(rel)
                if expected is None:expected=row.get("evidence",{}).get(filename)
                regular(rowroot/filename,rel,cap,expected)
            if "anchor48_parity" in found:
                d=directory(rowroot/"anchor48_parity")
                cp=anchor.checkpoint_files(rowroot,deadline)
                if complete:need(cp==row["summary"]["checkpoint_files"],"actual_baseline_first_last")
                for n,item in cp.items():
                    rel=f"rows/{name}/{n}";files[rel]={k:item[k] for k in ("pin","metadata")}
                    checkpoints[rel]=item
                    work["logical_files"]+=1;work["logical_bytes"]+=item["pin"]["bytes"]
                    need(work["logical_files"]<=2048 and work["logical_bytes"]<=EVIDENCE_CAP,"checkpoint_evidence_caps")
                need(stamp((rowroot/"anchor48_parity").lstat())==d,"stable_row_checkpoint_directory")
            need(stamp(rowroot.lstat())==before,"stable_row_directory")
        need(stamp(roots.lstat())==parent,"stable_rows_directory")
    elif complete:raise ValueError("missing_all_rows")
    need(stamp(OUTPUT.lstat())==top,"stable_output_inventory")
    state["complete"]=True
    return state

def main():
    global LAST
    need(len(sys.argv)==5 and sys.argv[1]=="--source-freeze-sha256" and sys.argv[3]=="--authority-sha256"
        and all(len(v)==64 and set(v)<=set("0123456789abcdef") for v in (sys.argv[2],sys.argv[4])),
        "fixed_single_comparison_arguments")
    need(sys.executable=="/usr/bin/python3.14" and __debug__ and
        sys.flags.isolated==sys.flags.no_site==sys.flags.dont_write_bytecode==1
        and Path(__file__).resolve()==SOURCE/"run_uji200.py" and ROOT.resolve(strict=True)==ROOT
        and SOURCE.resolve(strict=True)==SOURCE and not os.path.lexists(OUTPUT),
        "isolated_create_only_UJI200")
    os.umask(0o077);work=START+LIMITS["work_seconds"];final=START+LIMITS["final_seconds"]
    fr,ar=boot(SOURCE/"SOURCE_FREEZE.json",65536),boot(AUTH,262144)
    need(pin(fr)["sha256"]==sys.argv[2] and pin(ar)["sha256"]==sys.argv[4],"exact_source_and_Root_AUTH")
    freeze,auth=json.loads(fr),json.loads(ar)
    need(freeze["schema"]=="hepta.uji200.source-freeze.v1" and freeze["source_root"]==str(SOURCE)
        and 1<=len(freeze["files"])<=24 and all(type(n) is str and "/" not in n and "\\" not in n
            and n not in (".","..","SOURCE_FREEZE.json") for n in freeze["files"])
        and {p.name for p in SOURCE.iterdir()}==set(freeze["files"])|{"SOURCE_FREEZE.json"},
        "entire_flat_fixed_source")
    need(set(auth)=={"schema","approved","source_root","output_root","source_freeze","source_publication",
        "limits","data_results_review_complete","parity_results_review_complete","prerequisites"}
        and auth["schema"]=="hepta.uji200.authority.v1" and auth["approved"] is True
        and auth["source_root"]==str(SOURCE) and auth["output_root"]==str(OUTPUT)
        and auth["source_freeze"]==pin(fr) and auth["limits"]==LIMITS
        and type(auth["source_publication"]) is str and len(auth["source_publication"])==40
        and set(auth["source_publication"])<=set("0123456789abcdef")
        and set(auth["prerequisites"])=={"data","parity"},"explicit_Root_comparison_authority")
    need(freeze["files"]["byte_inputs.py"]==BYTE_PIN and freeze["files"]["owned_command.py"]==OWNER_PIN
        and pin(boot(SOURCE/"byte_inputs.py",65536))==BYTE_PIN,"original_reader_and_Owner")
    sys.path.insert(0,str(SOURCE));bio=importlib.import_module("byte_inputs")
    need(bio.READ_CAP==8589934592 and bio.READ_CALL_CAP==200000 and bio.WRITE_CAP==1073741824,
        "unchanged_original_global_IO_caps")
    source_before={};raw={}
    for name,wanted in freeze["files"].items():
        raw[name]=source_read(bio,SOURCE/name,wanted,work,source_before,keep=True)
    for path,data in ((SOURCE/"SOURCE_FREEZE.json",fr),(AUTH,ar)):
        need(source_read(bio,path,pin(data),work,source_before,True)==data,"literal_source_AUTH_readback")
    plan=json.loads(raw["EXECUTION_PLAN.json"]);bindings=json.loads(raw["INPUTS.json"])
    need(plan["source_root"]==str(SOURCE) and plan["output_root"]==str(OUTPUT) and plan["limits"]==LIMITS
        and set(plan["source_names"])==set(freeze["files"])
        and plan["source_core"]=={n:freeze["files"][n] for n in plan["source_core"]}
        and plan["comparison_binding"]==pin(raw["COMPARISON_BINDING.json"]),
        "fixed_complete_source_plan_and_comparison")
    need(bindings["schema"]=="hepta.uji200.fixed-inputs.v1" and bindings["future_actuals"]=={"data":None,"parity":None}
        and bindings["comparison_publication"]=="654b36c94b0019d568becd2a21786ad44aa50bfb"
        and plan["corrected_parity_only_erratum"]["fit_pair_index"]==256,"frozen_inputs_no_predicted_actual")
    import decimal
    import encodings.ascii
    import build_profile
    import pen_prepare
    import pen_checks
    import pen_anchor48_cases as anchor
    import worker_checks as checks
    import run_uji_data as runtime
    import pen_uji200_inputs as inputs
    import pen_uji200_calls as calls
    import pen_uji200_score as score
    for name in plan["loaded_modules"]:
        need(Path(sys.modules[name].__file__).resolve()==SOURCE/(name+".py"),"fixed_local_origin:"+name)
    OUTPUT.mkdir(mode=0o700);pen_prepare.sync_dir(ROOT)
    meter=pen_checks.Meter(OUTPUT);meter.aggregate_limit=2147483648
    result=dict(schema="hepta.uji200.execution-result.v1",passed=False,completed=False,first_error=None,
        cleanup_errors=[],source_before=source_before,source_after={},inputs_before={},inputs_after={},
        input_reads=[],admission={},execution={},score={},compiler={},workspace_before=None,
        workspace_after=None,runtime_before=None,runtime_after=None,runtime_unchanged=False,
        output_inventory_before_result=None,original_H_exit_code=1,original_quality_passed=False,
        planned_pair_calls=200,compile_calls=0,old_test_replays=0,fit_calls=0,new_exp_calls=0,risk_calls=0,
        original_science_replays=0,automatic_replay_allowed=False,physical_price=None,
        mode_A_cost_dominance=None,generalization_passed=None,delivery_committed=None,
        finite_empirical_B_acceptance=None,Root_actual_acceptance_required=True,
        writes=dict(attempted=[],attempts=[],reserved_bytes=0,complete={}),
        source_publication=auth["source_publication"],source_freeze=pin(fr),authority=pin(ar))
    LAST=result;parent=None;workspace=inputs.ORIGINAL_ROOT/"workspace";runtime_before=None

    def save(name,value,cap,deadline):
        bio.check_time(deadline);parts=Path(name).parts
        expected=GLOBAL_CAPS.get(name)
        if len(parts)==3 and parts[0]=="rows" and re.fullmatch(r"[0-9]{3}",parts[1]) and int(parts[1])<200 and parts[2]=="ROW.json":
            expected=65536
        need(expected==cap and name not in ("RESULT.json","MANIFEST.json")
            and name not in result["writes"]["attempted"],"one_fixed_append_only_JSON_output")
        data=score.canonical(value);need(len(data)<=cap,"fixed_JSON_byte_cap")
        book=result["writes"];book["attempted"].append(name);book["reserved_bytes"]+=len(data)
        need(book["reserved_bytes"]<=EVIDENCE_CAP,"shared_JSON_write_reservation")
        row=dict(name=name,expected_pin=pin(data),complete=False,first_error=None);book["attempts"].append(row)
        try:
            bio.write_new(OUTPUT/name,data)
            p,returned,meta=bio.read_file(OUTPUT/name,deadline,len(data),keep=True)
            need(returned==data and p==pin(data) and stat.S_IMODE(meta[2])==0o600,
                "whole_durable_JSON_readback")
            item=dict(pin=p,metadata=meta);row.update(item,complete=True);book["complete"][name]=item
            return item
        except BaseException as exc:
            row["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000]);raise

    def read(path,wanted,role):
        p=Path(path);need(p.is_absolute(),"absolute_frozen_input")
        need(len(result["input_reads"])<512,"finite_input_read_attempts")
        sensitive={inputs.DATA_ROOT/n for n in inputs.SENSITIVE}
        need(p not in sensitive or result["admission"].get("output_barrier_accepted") is True,
            "never_open_sensitive_UJI_files_before_200_commits")
        inputs.exact_pin(wanted,64*1024**2)
        row=dict(path=path,role=role,expected_pin=wanted,complete=False,first_error=None)
        result["input_reads"].append(row)
        try:
            actual,data,meta=bio.read_file(p,work,max(1,wanted["bytes"]),keep=True)
            observed=dict(pin=actual,metadata=meta)
            need(path not in result["inputs_before"] or result["inputs_before"][path]==observed,
                "same_repeated_visited_input")
            result["inputs_before"][path]=observed;row.update(observed)
            need(actual==wanted,"whole_original_input_pin:"+path)
            row["complete"]=True;return data
        except BaseException as exc:
            row["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000]);raise

    def close(label,fn):
        try:fn()
        except BaseException as exc:
            result["cleanup_errors"].append(dict(stage=label,type=type(exc).__name__,message=str(exc)[:2000]))

    try:
        need(not checks.OBSERVED and not checks.RESERVATIONS,"fresh_fixed_sequential_Owner_state")
        inference,receipt,materials,parent,atoms=inputs.admit(auth,bindings,read,work,result["admission"])
        expected={}
        for group in ("source_before","inputs_before","parity_inputs_before"):
            need(type(parent[group]) is dict and len(parent[group])<=256,"bounded_prior_identity_catalog")
            for path,item in parent[group].items():
                need(path not in expected or expected[path]==item,"prior_catalog_common_identity")
                expected[path]=item
        need(len(expected)<=256 and sum(x["pin"]["bytes"] for x in expected.values())<=64*1024**2,
            "whole_prior_data_source_and_artifact_input_bound")
        for path,item in expected.items():
            read(path,item["pin"],"fresh_corrected_parity_dependency")
            need(result["inputs_before"][path]==item,"fresh_full_previous_metadata:"+path)
        for name in ("MODEL","HEADS","INFERENCE_ELF"):
            spec=bindings["fixed"][name]
            need(spec["path"] in expected and result["inputs_before"][spec["path"]]==expected[spec["path"]],
                "actual_materials_from_same_accepted_parity_epoch")
        current=build_profile.snapshot(work);result["compiler"]["before"]=current
        need(current==parent["compiler"]["before"] and len(current["objects"])==97
            and current["bytes"]==637943421,"fresh_complete_original_compiler_runtime_not_new_build")
        need(len(parent["workspace_before"])==196 and
            sum(x["bytes"] for x in parent["workspace_before"].values())==2136696,
            "same_actual_196_source_workspace")
        result["workspace_before"]=bio.tree_identities(workspace,parent["workspace_before"],work)
        tmp=OUTPUT/"tmp";tmp.mkdir(mode=0o700);pen_prepare.sync_dir(OUTPUT)
        env=dict(parent["environment"],TMPDIR=str(tmp))
        result["environment"]=env
        result["environment_delta"]={"TMPDIR":dict(old=parent["environment"]["TMPDIR"],new=str(tmp))}
        runtime_before=runtime.runtime_snapshot(bio,work);result["runtime_before"]=runtime_before
        meter.sample(OUTPUT,work,strict=True)
        predictions=calls.run_rows(inference,materials,workspace,env,OUTPUT,work,meter,result["execution"],save)
        calls.admit_labels(result["execution"])
        result["admission"]["output_barrier_accepted"]=True
        labels=inputs.read_sensitive(result["admission"],read)
        quality,writers=score.score(predictions,labels,receipt,*atoms,
            lambda:bio.check_time(work),result["score"])
        result["comparison_output"]=save("COMPARISON.json",quality,GLOBAL_CAPS["COMPARISON.json"],work)
        result["writer_output"]=save("WRITERS.json",writers,GLOBAL_CAPS["WRITERS.json"],work)
        need(len(checks.OBSERVED)==200 and all(x["complete"] is True for x in checks.OBSERVED)
            and result["score"]["complete"] is True,"entire_200_fixed_law_complete")
        result["completed"]=True
    except BaseException as exc:
        result["first_error"]=dict(type=type(exc).__name__,message=str(exc)[:2000])

    def after_inputs(before,after):
        for path,item in before.items():
            p,_,meta=bio.read_file(Path(path),final,max(1,item["pin"]["bytes"]))
            after[path]=dict(pin=p,metadata=meta)
            need(after[path]==item,"complete_first_last:"+path)
    close("source_after",lambda:after_inputs(source_before,result["source_after"]))
    close("visited_inputs_after",lambda:after_inputs(result["inputs_before"],result["inputs_after"]))
    if parent is not None:
        def compiler_after():
            current=build_profile.snapshot(final);result["compiler"]["after"]=current
            need(result["compiler"].get("before") is not None and current==result["compiler"]["before"],
                "whole_original_compiler_runtime_unchanged")
        close("compiler_after",compiler_after)
        def workspace_after():
            result["workspace_after"]=bio.tree_identities(workspace,parent["workspace_before"],final)
            need(result["workspace_after"]==result["workspace_before"],"whole_original_workspace_unchanged")
        close("workspace_after",workspace_after)
        def prior_checkpoints_after():
            current=anchor.checkpoint_files(inputs.PARITY_ROOT,final)
            result["admission"]["parity"]["checkpoint_files_after"]=current
            need(current==result["admission"]["parity"]["checkpoint_files"],"accepted_parity_checkpoint_unchanged")
        close("prior_checkpoints_after",prior_checkpoints_after)
    if runtime_before is not None:
        def runtime_after():
            current=runtime.runtime_snapshot(bio,final);result["runtime_after"]=current
            need(current==runtime_before,"all_loaded_stdlib_files_and_mappings_unchanged")
            result["runtime_unchanged"]=True
        close("runtime_after",runtime_after)
    close("runtime_observation_output",lambda:save("RUNTIME.json",
        dict(before=result["runtime_before"],after=result["runtime_after"],
            unchanged=result["runtime_unchanged"],proc_IO=dict(runtime.PROC)),
        GLOBAL_CAPS["RUNTIME.json"],final))
    result["output_inventory_before_result"]={}
    close("output_inventory",lambda:output_inventory(bio,anchor,result,final,
        result["completed"],result["output_inventory_before_result"]))
    close("disk_after",lambda:meter.sample(OUTPUT,final,strict=True))
    result.update(commands=[summary_command(x) for x in checks.OBSERVED],
        stdout_reservations=list(checks.RESERVATIONS),IO=dict(bio.IO),
        reader_cap_after_owner_reservations=bio.READ_CAP,python_cleanup=list(bio.CLEANUP),
        disk=meter.report(),bootstrap=dict(BOOT),runtime_proc_IO=dict(runtime.PROC))
    result["passed"]=(result["completed"] and result["first_error"] is None and
        not result["cleanup_errors"] and not bio.CLEANUP and result["runtime_unchanged"])
    result["quality_passed"]=(result["score"].get("quality") or {}).get("quality_passed")
    result["declared_mechanism_resource_gates_passed"]=result["passed"]
    result["original_Owner_attempts"]=len(checks.OBSERVED)
    result["complete_parsed_native_pairs"]=sum(r.get("summary") is not None for r in result["execution"].get("rows",[]))
    result["unknown_native_work_prefix"]=(len(checks.OBSERVED)!=result["complete_parsed_native_pairs"])
    result["native_counts_if_all_complete"]=(dict(portfolios=200,begins=400,points=2400,
        paid_original_Emit=400,new_head_attempts=sum(r["summary"]["optional_started"]
            for r in result["execution"]["rows"]),risk_calls=0,fit_calls=0)
        if result["completed"] else None)
    result["scientific_status"]=("quality_failed" if result["passed"] and result["quality_passed"] is False
        else "pending_Root_actual_acceptance" if result["passed"] else "mechanism_or_resource_failed")
    data=score.canonical(result);need(len(data)<=GLOBAL_CAPS["RESULT.json"],"bounded_full_failure_inclusive_RESULT")
    bio.write_new(OUTPUT/"RESULT.json",data)
    actual,back,meta=bio.read_file(OUTPUT/"RESULT.json",final,len(data),keep=True)
    need(back==data and actual==pin(data) and stat.S_IMODE(meta[2])==0o600,"RESULT_fsync_full_readback")
    final_inventory={}
    output_inventory(bio,anchor,result,final,result["completed"],final_inventory)
    before=result["output_inventory_before_result"]
    need(final_inventory["complete"] is True and (not before.get("complete") or
        {k:v for k,v in final_inventory["files"].items() if k!="RESULT.json"}==before["files"]),
        "all_raw_output_evidence_stable_through_RESULT")
    files={k:v["pin"] for k,v in final_inventory["files"].items()}
    if result["passed"]:
        expected=set(GLOBAL_CAPS)-{"MANIFEST.json"}
        for i in range(200):
            prefix=f"rows/{i:03d}/";command=f"uji200_{i:03d}."
            expected|={prefix+command+k for k in TAIL_CAPS}|{prefix+"ROW.json",
                prefix+"anchor48_parity/BASELINE.pending.json",prefix+"anchor48_parity/BASELINE.json"}
        need(set(files)==expected and len(files)==1606,"all_200_times_eight_plus_six_global_members")
    manifest=dict(schema="hepta.uji200.manifest.v1",files=files,mechanism_passed=result["passed"],
        quality_passed=result["quality_passed"],declared_mechanism_resource_gates_passed=result["passed"],
        finite_empirical_B_acceptance=None,Root_actual_acceptance_required=True,
        original_H_exit_code=1,original_quality_passed=False,compile_calls=0,old_test_replays=0,
        fit_calls=0,new_exp_calls=0,risk_calls=0,automatic_replay_allowed=False,
        inventory_work=final_inventory["work"],final_controlled_IO_before_manifest=dict(bio.IO))
    mf=canonical(manifest);need(len(mf)<=GLOBAL_CAPS["MANIFEST.json"] and
        sum(x["bytes"] for x in files.values())+len(mf)<=EVIDENCE_CAP,"manifest_and_all_logical_evidence_cap")
    bio.write_new(OUTPUT/"MANIFEST.json",mf)
    need(bio.raw_file(OUTPUT/"MANIFEST.json",final,len(mf))==mf,"MANIFEST_fsync_full_readback")
    need(not bio.CLEANUP,"no_late_IO_close_error")
    summary=dict(passed=result["passed"],quality_passed=result["quality_passed"],
        RESULT=pin(data),MANIFEST=pin(mf),original_Owner_attempts=len(checks.OBSERVED),
        input_read_attempts=len(result["input_reads"]),
        sensitive_UJI_reads=result["admission"].get("sensitive_read_attempts",[]),
        first_error=result["first_error"],cleanup_errors=result["cleanup_errors"],
        original_H_exit_code=1,original_quality_passed=False,new_exp_calls=0,risk_calls=0,
        Root_actual_acceptance_required=True,automatic_replay_allowed=False,
        elapsed_seconds=time.monotonic()-START)
    text=json.dumps(summary,sort_keys=True,allow_nan=False)
    need(len(text.encode())<=65536,"bounded_public_summary");print(text,flush=True)
    return 0 if result["passed"] else 1

if __name__=="__main__":
    try:raise SystemExit(main())
    except Exception as exc:
        print(json.dumps(dict(passed=False,late_error=dict(type=type(exc).__name__,message=str(exc)[:2000]),
            first_error=LAST.get("first_error"),original_quality_passed=False,
            automatic_replay_allowed=False),sort_keys=True),flush=True)
        raise SystemExit(1)
