"""One bounded process-management fixture; no model or native solver execution."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import time
import traceback

sys.dont_write_bytecode = True


def proc_observation(pid):
    root = Path(f"/proc/{pid}")
    if not root.exists():
        return dict(pid=pid,exists=False)
    result = dict(pid=pid,exists=True)
    try:
        tail = (root/"stat").read_text().rpartition(") ")[2].split()
        result.update(state=tail[0],ppid=int(tail[1]),pgrp=int(tail[2]),session=int(tail[3]))
        result["children"] = {task.name:(task/"children").read_text() for task in (root/"task").iterdir()}
    except FileNotFoundError:
        result["vanished_during_read"] = True
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    source = Path(args.transport).resolve()
    raw = source.read_bytes()
    os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:1])
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(5,5))
    spec = importlib.util.spec_from_file_location("transport_fixture",source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    child_code = "import time;time.sleep(15)"
    parent_code = ("import subprocess,sys,time,json,os\n"
        "p=subprocess.Popen([sys.executable,'-c',"+repr(child_code)+"],start_new_session=True)\n"
        "print(json.dumps({'parent':os.getpid(),'child':p.pid,'child_group':os.getpgid(p.pid)}),flush=True)\n"
        "time.sleep(15)")
    process = subprocess.Popen([sys.executable,"-c",parent_code],stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE,text=True,start_new_session=True)
    began,known = time.perf_counter(),[]
    result = dict(schema="hepta.completion-transport-tree-fixture.v2",passed=False,
        source=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),
        scope="Owned standard-library parent/child with independent sessions; no Torch/model/native solver")
    try:
        selector = selectors.DefaultSelector()
        selector.register(process.stdout,selectors.EVENT_READ)
        if not selector.select(3):
            raise RuntimeError("owned fixture process did not report within three seconds")
        ids = json.loads(process.stdout.readline())
        known.append(ids["child"])
        result["reported_ids"] = ids
        result["before"] = [proc_observation(pid) for pid in (process.pid,ids["child"])]
        if ids["parent"] != process.pid or ids["child_group"] != ids["child"]:
            raise ValueError("fixture session contract")
        killed = module.kill_scientific_tree(process)
        result["killed"] = killed
        deadline = time.perf_counter()+1
        while time.perf_counter()<deadline:
            child = proc_observation(ids["child"])
            if not child["exists"] or child.get("state")=="Z":
                break
            time.sleep(.01)
        result["after"] = [proc_observation(pid) for pid in (process.pid,ids["child"])]
        if (set(killed)!={process.pid,ids["child"]} or process.returncode!=-signal.SIGKILL
                or any(row["exists"] and row.get("state")!="Z" for row in result["after"])):
            raise ValueError("owned descendant remained outside the termination set")
        result["passed"] = True
    except Exception as error:
        result["error"] = dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        for pid in [*known,process.pid]:
            try:
                os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait(timeout=2)
        result.update(elapsed_seconds=time.perf_counter()-began,affinity=sorted(os.sched_getaffinity(0)),
                      rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),fixture_parent_exit=process.returncode)
        with Path(args.output).open("x") as stream:
            json.dump(result,stream,sort_keys=True,indent=2)
            stream.write("\n")
    print(json.dumps(result,sort_keys=True))
    return 0 if result["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
