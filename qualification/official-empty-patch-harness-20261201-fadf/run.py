"""Qualify one frozen empty-patch harness; never generate a replacement task."""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time

from bootstrap import identity, prepare
from custody import collect
from fixed_inputs import REPOSITORY, ROOT, load_inputs
from host_commands import CommandOwner, failure, require, save_json
from runtime_code import observe

BASE = "d82cbcd834782f474c29f0ec178dcee552225e92"
OLD = "qualification/official-testspec-generation-20261201-fadf/"
DEPENDENCIES = [OLD+"generation/"+name for name in ["verify_dependencies.py","wheel_payload.py",
                "wheel_payload_controls.py","frozen_inputs.py","GENERATION_PROTOCOL.json"]]
DEPENDENCIES += [OLD+"evidence-epoch2/GENERATION_CANDIDATE_INPUTS.json.gz",OLD+"evidence-epoch2/ORIGINAL.zip",
                 "scripts/format.py","scripts/just-shell.py","scripts/check_blob_size.py","justfile",
                 ".github/blob-size-allowlist.txt"]


def main():
    require(len(sys.argv)==2,"one fresh qualification directory")
    root = Path(sys.argv[1]).resolve()
    root.mkdir(mode=0o700)
    output = root/"evidence"
    output.mkdir(mode=0o700)
    work = root/"work"
    temporary = root/"tmp"
    temporary.mkdir(mode=0o700)
    started = time.monotonic_ns()
    started_cpu = time.process_time_ns()
    deadline = time.monotonic()+2100
    environment = {key:os.environ[key] for key in ["PATH","LD_LIBRARY_PATH","LANG","LC_ALL"] if key in os.environ}
    environment.update(PYTHONDONTWRITEBYTECODE="1",PYTHONNOUSERSITE="1",TMPDIR=str(temporary),
                       PIP_CONFIG_FILE=os.devnull,PIP_DISABLE_PIP_VERSION_CHECK="1")
    commands = CommandOwner(output/"commands",environment,deadline)
    result = {"status":"FAILED_OR_NOT_STARTED","assigned_tasks":1,"task_replacements":0,
              "external_model_calls":0,"gold_solution_patch_reads":0,"consumed_final_reads":0,
              "scientific_admission":"BLOCKED","training":0,"adoption":0,"payment":0,
              "full_physical_costs_verified":False,"docker_daemon_cpu":"UNKNOWN",
              "bootstrap_action_download_costs":"OUTSIDE_THIS_DRIVER"}
    before = None
    expected = None
    tools = {}

    def snapshot(label):
        prefix = label.lower().replace("_","-")
        head = commands.run(prefix+"-head",["git","rev-parse","HEAD"],REPOSITORY).decode().strip()
        tree = commands.run(prefix+"-tree",["git","rev-parse","HEAD^{tree}"],REPOSITORY).decode().strip()
        status = commands.run(prefix+"-status",["git","status","--porcelain"],REPOSITORY).decode()
        files = {}
        for name in sorted(set(expected)|set(DEPENDENCIES)):
            raw = (REPOSITORY/name).read_bytes()
            files[name] = identity(raw)
            if label=="SOURCE_BEFORE":
                target = output/"SOURCE"/name
                target.parent.mkdir(parents=True,exist_ok=True)
                with target.open("xb") as handle:
                    handle.write(raw)
        observed = {"head":head,"tree":tree,"status":status,"files":files}
        save_json(output/(label+".json"),observed)
        require(status=="","source checkout must remain clean")
        return observed

    try:
        require(sys.version_info[:3]==(3,12,8) and sys.platform=="linux","fixed Linux CPython")
        require(os.environ["GITHUB_RUN_ATTEMPT"]=="1","one automatic qualification attempt")
        expected = json.loads((ROOT/"SCOPE.json").read_bytes())["changed_paths"]
        require(len(expected)==len(set(expected)),"unique owning scope")
        before = snapshot("SOURCE_BEFORE")
        require(before["head"]==os.environ["SOURCE_SHA"],"actual immutable qualifier source")
        commands.run("source-ancestor",["git","merge-base","--is-ancestor",BASE,"HEAD"],REPOSITORY)
        changed = commands.run("source-scope",["git","diff","--name-only",BASE,"HEAD"],REPOSITORY).decode().splitlines()
        require(set(changed)==set(expected),"only the predeclared new harness paths changed")
        raw_tree = commands.run("original-dependencies",["git","ls-tree","-rz","--full-tree",BASE,"--",*DEPENDENCIES],REPOSITORY)
        originals = {}
        for item in raw_tree.split(b"\0"):
            if item:
                header,name = item.split(b"\t",1)
                mode,kind,blob = header.decode().split()
                require(kind=="blob" and mode in {"100644","100755"},"ordinary original dependency")
                originals[name.decode()] = {"git_blob":blob,"mode":mode}
        require(set(originals)==set(DEPENDENCIES),"all original inherited dependencies identified")
        for name,pin in originals.items():
            raw = (REPOSITORY/name).read_bytes()
            require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==pin["git_blob"],"exact base dependency bytes")
        save_json(output/"ORIGINAL_DEPENDENCIES.json",originals)
        for path in ROOT.glob("*.py"):
            ast.parse(path.read_bytes(),filename=path.name)
        for name in ["git","node","just","docker","systemctl","systemd-run","sudo",sys.executable]:
            path = Path(shutil.which(name,path=environment.get("PATH")) or name).resolve()
            require(path.is_file(),"real required worker tool: "+name)
            with path.open("rb") as handle:
                raw = handle.read(256*1024**2+1)
            require(len(raw)<=256*1024**2,"bounded host tool observation")
            tools[str(path)] = identity(raw)
        save_json(output/"HOST_TOOL_FILES_BEFORE.json",{"files":tools,
                  "scope":"pre-execution file observations, not an independent execution attestation"})
        controls = json.loads(commands.run("owned-command-controls",[sys.executable,"-B",str(ROOT/"command_controls.py"),
            str(output/"command-controls")],root,timeout=30))
        require(controls["status"]=="OWNED_SUBPROCESS_CONTROLS_PASS" and controls["controls_passed"]==6,
                "all six physical owned-subprocess controls")
        inventory_controls = json.loads(commands.run("unit-inventory-controls",
            [sys.executable,"-B",str(ROOT/"unit_inventory_controls.py"),str(output/"unit-inventory-controls.json")],
            root,timeout=30))
        require(inventory_controls["status"]=="PURE_UNIT_FILE_INVENTORY_CONTROLS_PASS"
                and inventory_controls["controls_passed"]==14,"all fourteen pure inventory controls")
        python = prepare(work,output,commands,deadline-120)
        load_inputs(work/"inputs",work/"official-source")
        commands.run("fixed-evaluator",[python,"-B",str(ROOT/"supervisor.py"),str(work/"inputs"),
            str(work/"official-source"),str(output/"execution"),os.environ["GITHUB_RUN_ID"],str(deadline)],
            work,timeout=2100,accepted=(0,1))
        result["actual_supervisor_returncode"] = commands.records[-1]["returncode"]
        result["execution"] = json.loads((output/"execution/RESULT.json").read_bytes())
        observe(output/"outer-code")
        result["code_custody"] = collect(work,output,before,tools)
        load_inputs(work/"inputs",work/"official-source")
        require(result["actual_supervisor_returncode"]==0
                and result["execution"]["status"]=="EXPECTED_EMPTY_BASELINE_OBSERVED",
                "one actual empty-patch baseline must meet the frozen complete-panel gate")
        require(result["code_custody"]["status"]=="OBSERVED_CODE_BYTES_BOUND",
                "all three actual loaded-code reports are required for qualification")
        commands.run("blob-policy",[sys.executable,"scripts/check_blob_size.py","--base",BASE,"--head","HEAD",
                     "--allowlist",".github/blob-size-allowlist.txt"],REPOSITORY)
        actual_fmt = commands.run("final-format",["just","fmt","--base",BASE],REPOSITORY/"codex-rs")
        require(actual_fmt.decode().strip()=="No changed files need formatting. Use --all for a full repository check.",
                "unexpected additional repository formatter scope")
        require(snapshot("SOURCE_AFTER")==before,"source changed after qualification")
        require(time.monotonic()<deadline,"whole driver deadline")
        result["status"] = "EMPTY_PATCH_HARNESS_QUALIFIED_NO_MODEL_OR_LEARNING_CLAIM"
    except BaseException as error:
        result.update(status="FAILED_OR_INCOMPLETE",**failure(error))
    finally:
        for name in ["dependency-verification","official-source","inputs"]:
            if (work/name).is_dir():
                try:
                    shutil.copytree(work/name,output/name)
                except BaseException as error:
                    result.setdefault("retention_errors",{})[name] = failure(error)
                    result["status"] = "EVIDENCE_RETENTION_INCOMPLETE"
        if expected is not None and not (output/"SOURCE_AFTER.json").exists():
            try:
                snapshot("SOURCE_AFTER")
            except BaseException as error:
                result["source_after_error"] = failure(error)
        result.update(driver_wall_ns=time.monotonic_ns()-started,driver_self_cpu_ns=time.process_time_ns()-started_cpu,
                      commands=commands.records,task_calls="UNKNOWN" if any(row["name"]=="fixed-evaluator" and "pid" in row
                      for row in commands.records) else 0,
                      cost_scope="nested host wait4/process CPU and persistent parent container CPU are separate; daemon/global cost remains unknown",
                      cleanup_scope="a forced outer timeout may leave cleanup unconfirmed; such an outcome never qualifies")
        if "execution" in result:
            result["task_calls"] = result["execution"].get("worker",{}).get("task_attempts","UNKNOWN")
        files = [path for path in output.rglob("*") if path.is_file()]
        total = sum(path.stat().st_size for path in files)
        entries = {str(path.relative_to(output)):identity(path.read_bytes()) for path in sorted(files)}
        result.update(driver_wall_ns=time.monotonic_ns()-started,driver_self_cpu_ns=time.process_time_ns()-started_cpu,
                      driver_cost_scope="through bulk custody copying and hashing; excludes final receipt/manifest writes and hosted upload")
        if time.monotonic()>=deadline:
            result["status"] = "DEADLINE_EXCEEDED_DURING_EVIDENCE_SEALING"
        result_raw = (json.dumps(result,indent=2)+"\n").encode()
        entries["RESULT.json"] = identity(result_raw)
        manifest_bytes = len((json.dumps(entries,indent=2)+"\n").encode())
        if total+len(result_raw)+manifest_bytes>512*1024**2:
            result["status"] = "EVIDENCE_SIZE_ADMISSION_FAILED_ORIGINAL_BYTES_RETAINED"
            result_raw = (json.dumps(result,indent=2)+"\n").encode()
            entries["RESULT.json"] = identity(result_raw)
        save_json(output/"RESULT.json",result)
        save_json(output/"MANIFEST.json",entries)
        print(json.dumps({"status":result["status"],"assigned_tasks":1,"task_calls":result["task_calls"],
                          "external_model_calls":0,"scientific_admission":"BLOCKED","manifest_entries":len(entries)}))
    return 0 if result["status"]=="EMPTY_PATCH_HARNESS_QUALIFIED_NO_MODEL_OR_LEARNING_CLAIM" else 1


if __name__=="__main__":
    raise SystemExit(main())
