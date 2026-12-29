"""Four predeclared supervisor fixtures, including a writing orphaned session."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback


def file_identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--supervisor",required=True)
    parser.add_argument("--output",required=True)
    args = parser.parse_args()
    root = Path(args.output).resolve()
    root.mkdir(mode=0o700,exist_ok=False)
    supervisor = Path(args.supervisor).resolve()
    os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:1])
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    unrelated = subprocess.Popen([sys.executable,"-c","import time;time.sleep(20)"],start_new_session=True)
    cases,errors = [],[]
    specifications = [dict(name="normal",deadline=2),dict(name="exit7",deadline=2),
                      dict(name="orphan_writer",deadline=2),dict(name="timeout_writer",deadline=1.5)]
    try:
        for specification in specifications:
            name = specification["name"]
            directory = root/name
            directory.mkdir(mode=0o700)
            marker = directory/"writer.ready"
            worker = ("from pathlib import Path\nimport time\n"
                "until=time.perf_counter()+2\n"
                "while time.perf_counter()<until:\n"
                " print('owned-writer-line',flush=True)\n"
                " Path("+repr(str(marker))+").write_text('ready')\n"
                " time.sleep(.01)\n")
            if name in ("normal","exit7"):
                command = "print('fixture leader',flush=True);raise SystemExit("+("0" if name=="normal" else "7")+")"
            else:
                command = ("from pathlib import Path\nimport os,subprocess,sys,time\n"
                    "p=subprocess.Popen([sys.executable,'-c',"+repr(worker)+"],start_new_session=True)\n"
                    "deadline=time.perf_counter()+1.5\n"
                    "while not Path("+repr(str(marker))+").exists():\n"
                    " if time.perf_counter()>deadline:raise RuntimeError('writer never became ready')\n"
                    " time.sleep(.005)\n"+("os._exit(0)\n" if name=="orphan_writer" else "time.sleep(15)\n"))
            config = dict(schema="hepta.completion-supervisor-command.v1",
                argv=[sys.executable,"-c",command],deadline_seconds=specification["deadline"],
                stdout=str(directory/"science.stdout.log"),stderr=str(directory/"science.stderr.log"))
            (directory/"command.json").write_text(json.dumps(config,sort_keys=True,indent=2)+"\n")
            result = None
            try:
                with (directory/"supervisor.stdout.log").open("xb") as out,(directory/"supervisor.stderr.log").open("xb") as err:
                    process = subprocess.Popen([sys.executable,"-B",str(supervisor),"--config",str(directory/"command.json"),
                        "--receipt",str(directory/"SUPERVISOR_RECEIPT.json")],stdout=out,stderr=err,start_new_session=True)
                    try:
                        process.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        process.terminate()
                        try:
                            process.wait(timeout=6)
                        except subprocess.TimeoutExpired:
                            process.kill()
                            process.wait(timeout=2)
                        raise
                result = json.loads((directory/"SUPERVISOR_RECEIPT.json").read_text())
                assert result["complete_tree_quiescent"] and result["subreaper_readback"]
                assert unrelated.poll() is None,"unrelated owned sibling was killed"
                if name=="normal":
                    assert result["passed"] and process.returncode==0 and result["scientific_exit_code"]==0
                elif name=="exit7":
                    assert not result["passed"] and result["scientific_exit_code"]==7
                elif name=="orphan_writer":
                    assert not result["passed"] and result["scientific_exit_code"]==0 and result["leader_left_descendants"]
                else:
                    assert not result["passed"] and result["scientific_timeout"] and result["scientific_exit_code"]==-9
                # Only now, after ECHILD, inspect/hash the log formerly being written.
                before = file_identity(directory/"science.stdout.log")
                time.sleep(.03)
                after = file_identity(directory/"science.stdout.log")
                assert before==after
                if name.endswith("writer"):
                    assert marker.exists() and b"owned-writer-line" in (directory/"science.stdout.log").read_bytes()
                cases.append(dict(name=name,passed=True,supervisor=result,stable_log=after,
                                  unrelated_sibling_alive=True))
            except Exception as error:
                errors.append(dict(name=name,type=type(error).__name__,message=str(error),traceback=traceback.format_exc()))
                cases.append(dict(name=name,passed=False,supervisor=result))
    finally:
        unrelated.kill()
        unrelated.wait(timeout=2)
    report = dict(schema="hepta.completion-supervisor-fixtures.v2",passed=not errors and len(cases)==4,
        supervisor=file_identity(supervisor),qualifier=file_identity(Path(__file__)),cases=cases,errors=errors,
        scope="Actual owned standard-library process fixtures only; no Torch/model/native solver/data execution",
        scientific_source_modified=False,affinity=sorted(os.sched_getaffinity(0)),
        per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)))
    (root/"QUALIFICATION.json").write_text(json.dumps(report,sort_keys=True,indent=2)+"\n")
    print(json.dumps(dict(passed=report["passed"],cases=len(cases),errors=errors,report=file_identity(root/"QUALIFICATION.json"))))
    return 0 if report["passed"] else 1


if __name__=="__main__":
    raise SystemExit(main())
