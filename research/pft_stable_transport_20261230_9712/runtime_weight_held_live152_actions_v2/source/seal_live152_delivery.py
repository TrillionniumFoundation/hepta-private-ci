"""Post-terminal byte custody only; never imports model, helper or supplier."""
import argparse
import os
from pathlib import Path
import resource
import stat
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from acceptance_common import create_bytes, directory, encoded, error, loads, need, pin, read_exact

NS = "pft971240-runtime-held-live152-actions-v2"
TOTAL = 160 << 20
CAP = 65536


def scan(root, byte_cap, count_cap, io):
    root = directory(root)
    stack, rows, total = [root], [], 0
    while stack:
        folder = stack.pop()
        with os.scandir(folder) as entries:
            entries = sorted(entries,key=lambda x:x.name)
        for e in entries:
            st = e.stat(follow_symlinks=False)
            need(st.st_uid == os.geteuid() and not st.st_mode & 0o022,
                 "CUSTODY_OWNERSHIP")
            p = Path(e.path)
            if stat.S_ISDIR(st.st_mode):
                stack.append(p)
                continue
            need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and
                 len(rows) < count_cap, "CUSTODY_FILE_TYPE_COUNT")
            raw = read_exact(p,cap=byte_cap,io=io)
            total += len(raw)
            need(total <= byte_cap, "CUSTODY_TOTAL")
            rows.append({"path":p.relative_to(root).as_posix(),**pin(raw)})
    return {"bytes":total,"files":sorted(rows,key=lambda x:x["path"])}


def outputs(values):
    destination = Path(os.environ["GITHUB_OUTPUT"])
    st = destination.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid == os.geteuid() and
         not st.st_mode & 0o022 and st.st_nlink == 1, "GITHUB_OUTPUT_FILE")
    raw = "".join(k+"="+v+"\n" for k,v in values.items()).encode("ascii")
    fd = os.open(destination,os.O_WRONLY|os.O_APPEND|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd,raw[offset:])
            need(n > 0,"OUTPUT_APPEND")
            offset += n
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out",required=True)
    parser.add_argument("--launcher",required=True)
    args = parser.parse_args()
    start, cpu = time.monotonic(), time.process_time()
    result = {"schema":"pft.held152-actions-delivery.v2","complete":False,
        "model_completed":False,"scientific_gates_passed":None,"raw_model_archive_complete":False,
        "terminal_unknown":True,"upload_artifacts":False,"errors":[],"io":{},
        "source_or_model_execution":False,"tensor_or_ELF_decode":False}
    out, launcher, delivery = Path(args.out), Path(args.launcher), None
    try:
        need(sys.platform=="linux" and sys.flags.isolated and sys.flags.no_site,
             "SEAL_INTERPRETER")
        resource.setrlimit(resource.RLIMIT_CPU,(20,25))
        resource.setrlimit(resource.RLIMIT_AS,(512 << 20,512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE,(4 << 20,4 << 20))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        run_id = os.environ["GITHUB_RUN_ID"]
        need(os.environ.get("GITHUB_RUN_ATTEMPT")=="1" and run_id.isdecimal() and
             out.name==NS+"-"+run_id and launcher.name==NS+"-launcher-"+run_id and
             out.parent==launcher.parent==Path(os.environ["RUNNER_TEMP"]),
             "SEAL_FIXED_PATHS")
        directory(out)
        directory(launcher)
        delivery = out/"delivery"
        delivery.mkdir(mode=0o700,exist_ok=False)
        launch = scan(launcher,8 << 20,8,result["io"])
        need({x["path"] for x in launch["files"]}=={"entry.stdout","entry.stderr","entry.exit"},
             "COMPLETE_SHELL_RECORDS")
        shell_exit_raw = read_exact(launcher/"entry.exit",cap=16,io=result["io"])
        need(shell_exit_raw.endswith(b"\n") and shell_exit_raw[:-1].isdigit() and
             0 <= int(shell_exit_raw) <= 255, "ACTUAL_SHELL_EXIT")
        result["shell_exit"] = int(shell_exit_raw)
        result["launcher_inventory"] = launch
        art = directory(out/"artifacts")
        receipt_raw = read_exact(art/"RUN_RECEIPT.json",cap=512 << 10,io=result["io"])
        receipt = loads(receipt_raw)
        stdout = read_exact(launcher/"entry.stdout",cap=512 << 10,io=result["io"])
        need(receipt["schema"]=="pft.held152-actions.v2" and
             receipt["actions"]["run_id"]==run_id and
             receipt["actions"]["namespace"]==NS and receipt_raw==stdout,
             "EXACT_FINAL_RECEIPT_AND_STDOUT")
        result["receipt"] = pin(receipt_raw)
        result["terminal_unknown"] = receipt["terminal_unknown"]
        need(receipt["terminal_unknown"] is False and
             all(x.get("terminal_unknown") is False for x in receipt["phases"]),
             "KNOWN_TERMINAL_ONLY")
        inventory = scan(art,TOTAL,128,result["io"])
        result["artifact_inventory"] = inventory
        result["raw_model_archive_complete"] = bool(
            receipt.get("archive",{}).get("completed") and
            receipt.get("archive",{}).get("promoted_fsynced"))
        if receipt["completed"]:
            need(result["shell_exit"]==0 and receipt["scientific_completed"] is True and
                 receipt["errors"]==[] and receipt["source_unchanged"] is True and
                 receipt["inventory_complete"] is True and
                 result["raw_model_archive_complete"], "COMPLETE_MODEL_DELIVERY")
            result["model_completed"] = True
            result["scientific_gates_passed"] = receipt["scientific_gates_passed"]
        else:
            need(result["shell_exit"]!=0, "FAILURE_EXIT_NOT_ZERO")
        result["complete"] = True
        result["raw_bytes_before_seal"] = inventory["bytes"]+launch["bytes"]
        need(result["raw_bytes_before_seal"]+2*CAP <= TOTAL,"TOTAL160_INCLUDES_LAUNCHER")
        result["upload_artifacts"] = True
    except BaseException as exc:
        result["errors"].append(error(exc,"delivery"))
        result["complete"] = False
        result["upload_artifacts"] = False
    result["prefix_cost"] = {"wall_seconds":time.monotonic()-start,
        "self_cpu_seconds":time.process_time()-cpu,"excludes_imports_final_encode_write":True}
    result["scope"] = ("Complete refers to known-terminal observed saved files. It does not turn "
        "a failed fixture into a pass. UNKNOWN or absent receipt has no complete artifact claim. "
        "Source identity is in frozen Git and the owning receipt; no candidate code was imported here.")
    raw = encoded(result)
    need(len(raw)<=CAP,"SEAL_CAP")
    if delivery is not None:
        create_bytes(delivery/"DELIVERY_SEAL.json",raw,CAP)
    outputs({"upload_artifacts":"true" if result["upload_artifacts"] else "false",
             "model_completed":"true" if result["model_completed"] else "false"})
    sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
    return 0 if result["complete"] else 1


if __name__=="__main__":
    raise SystemExit(main())
