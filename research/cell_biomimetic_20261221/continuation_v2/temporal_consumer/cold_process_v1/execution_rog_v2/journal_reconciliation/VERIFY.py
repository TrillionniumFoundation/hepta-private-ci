#!/usr/bin/env python3
"""One retained-artifact reconciliation. Runs no test, task, learner, or native kernel."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,time,xml.etree.ElementTree as ET
BASE=Path(__file__).resolve().parent
def sha(data): return hashlib.sha256(data).hexdigest()
def pin(path):
    data=path.read_bytes();return {"bytes":len(data),"sha256":sha(data)}
def write(path,value):
    data=value if isinstance(value,bytes) else (json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as out:out.write(data)
def load(path):return json.loads(path.read_bytes())
def main():
    parser=__import__("argparse").ArgumentParser(description=__doc__)
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--run",action="store_true")
    args=parser.parse_args()
    freeze_raw=(BASE/"SOURCE_FREEZE.json").read_bytes()
    assert sha(freeze_raw)==args.freeze_sha256
    frozen=json.loads(freeze_raw)
    for path,want in frozen["files"].items():assert pin(Path(path))==want,path
    q=Path(frozen["qualification"]);ws=Path(frozen["workspace"])
    prepared=load(q/"preparation/PREPARED.json")
    for path,want in prepared["files"].items():assert pin(Path(path))==want,path
    delta=load(q/"execution/AFTER_STAGE_3.json")
    assert len(delta["unexpected_content_changes"])==1
    journal=Path(delta["unexpected_content_changes"][0])
    exported=load(q/"runtime/WARM_EXPORT.json")
    expected=Path(exported["authbus_root"])/"fleet/agents"/exported["agent_id"]/"home/objective-run-start-v1/journal.bin"
    assert journal==expected and journal.resolve(strict=True)==journal and not journal.is_symlink()
    snapshots=load(q/"execution/WARM_SNAPSHOTS.json")
    rows=[r for r in snapshots["files"] if r["original_path"]==str(journal)]
    assert len(rows)==1
    before=Path(rows[0]["snapshot"])
    assert pin(before)=={k:rows[0][k] for k in ("bytes","sha256")}
    profile=journal.parent.parent/"objective-capture-profile.json"
    profile_rows=[r for r in snapshots["files"] if r["original_path"]==str(profile)]
    assert len(profile_rows)==1
    frozen_profile=Path(profile_rows[0]["snapshot"])
    assert pin(frozen_profile)==pin(profile)=={k:profile_rows[0][k] for k in ("bytes","sha256")}
    changed=[r for r in delta["observed_changes"] if r["path"]==str(journal)]
    assert len(changed)==1 and changed[0]["allowed"] is False
    assert pin(journal)=={k:changed[0]["after"][k] for k in ("bytes","sha256")}
    assert journal.read_bytes().startswith(before.read_bytes())
    failed=load(q/"execution/FAILURE.json")
    assert failed["error"]=="ValueError('unexpected original content changes preserved in actual delta')"
    assert len(failed["completed_stages"])==3 and failed["retry_performed"] is False
    for index,stage in enumerate(failed["completed_stages"],1):
        assert stage["returncode"]==0 and stage["retries"]==0
        target=stage["argv"][stage["argv"].index("-E")+1]
        assert target.startswith("test(/::") and target.endswith("$/)")
        name=target[len("test(/::"):-len("$/)")]
        path=q/"execution"/f"{index}-{name}"/"junit.xml"
        cases=ET.fromstring(path.read_bytes()).findall(".//testcase")
        assert len(cases)==1 and cases[0].get("name","").endswith("::"+name)
        assert not any(cases[0].find(k) is not None for k in ("failure","error","skipped"))
    assert load(q/"execution/AFTER_STAGE_2.json")["unexpected_content_changes"]==[]
    warm=load(q/"runtime/WARM_RESULT.json");cold=load(q/"runtime/COLD_RESULT.json")
    refusal=load(q/"runtime/missing-frontier-copy/REFUSAL_RESULT.json")
    assert len({warm["pid"],cold["pid"],refusal["pid"]})==3
    assert cold["protected"]["protected_content_unchanged"] and cold["protected"]["protected_files"]==64
    output=args.output.absolute()
    assert not output.exists() and output.parent.resolve(strict=True)==output.parent
    argv=[frozen["rustc"],"--edition=2024","--crate-name","hepta_cold_journal_readonly",
          "-C","debuginfo=0","-L","dependency="+frozen["dependency_directory"]]
    for name,path in frozen["libraries"].items():argv+=["--extern",name+"="+path]
    argv += [str(BASE/"verify_journal.rs"),"-o",str(output/"verify-journal")]
    plan={"schema":"hepta.temporal-cold.journal-reconciliation-plan.v1","compile_argv":argv,
          "readback_argv":[str(output/"verify-journal"),str(before),str(journal),str(q/"runtime"),str(frozen_profile)],
          "frozen":args.freeze_sha256,"run":args.run,"rust_tests":0,"new_training_or_task_calls":0}
    if not args.run:print(json.dumps(plan,sort_keys=True));return
    output.mkdir()
    write(output/"PLAN.json",plan)
    observed={path:pin(Path(path)) for path in frozen["files"]}
    sys.path.insert(0,str(ws/"research/cell_biomimetic_20261221/continuation_v2/temporal_consumer/cold_process_v1"))
    import PROCESS_EVIDENCE as original
    export=load(q/"runtime/WARM_EXPORT.json")
    original_rows,original_sockets=original.collect(q/"runtime",export)
    before_original={r["path"]:r for r in original_rows}
    stages=[]
    for label,command in [("compile",argv),("readback",plan["readback_argv"])]:
        started=time.time_ns()
        with (output/(label+".stdout")).open("xb") as out,(output/(label+".stderr")).open("xb") as err:
            proc=subprocess.run(command,env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1"),stdout=out,stderr=err)
        record={"argv":command,"returncode":proc.returncode,"started_ns":started,"ended_ns":time.time_ns()}
        write(output/(label+".PROCESS.json"),record);stages.append(record)
        assert proc.returncode==0,label
    result=load(output/"readback.stdout")
    assert result["status"]=="PASS_ORIGINAL_PUBLIC_JOURNAL_READBACK"
    for path,want in observed.items():assert pin(Path(path))==want,path
    after_original,after_sockets=original.collect(q/"runtime",export)
    assert {r["path"]:r for r in after_original}==before_original
    assert after_sockets==original_sockets
    seal=load(q/"runtime/WARM_SEAL.json");mutation_plan=load(q/"execution/DECLARED_MUTATIONS.json")
    unchanged_driver_delta=original.compare(q/"runtime",export,seal,mutation_plan)
    assert unchanged_driver_delta==delta
    write(output/"ORIGINAL_DRIVER_DELTA_STILL_FAILS.json",unchanged_driver_delta)
    final={"status":"PASS_RETAINED_ARTIFACT_RECONCILIATION","original_driver_exit":1,"original_driver_changed":False,
           "original_driver_unexpected_path":str(journal),"correction":"Exact existing new-task journal append validated by original public Rust owner; no path wildcard exemption.",
           "original_journal_before":pin(before),"original_journal_after":pin(journal),
           "readback":result,"direct_link_inputs":{k:pin(Path(v)) for k,v in frozen["libraries"].items()},
           "validator_binary":pin(output/"verify-journal"),"processes":stages,
           "all_observed_original_rows_unchanged_during_readback":len(before_original),"protected_files":64,
           "new_rust_tests":0,"new_training_calls":0,"new_task_scorer_calls":0,
           "v2_actual_test_processes":[warm["pid"],refusal["pid"],cold["pid"]],
           "claim":"Supplemental historical verification, not a claim that the original v2 driver passed."}
    write(output/"RESULT.json",final)
    print(json.dumps(final,sort_keys=True))
if __name__=="__main__":
    main()
