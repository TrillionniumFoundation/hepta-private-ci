"""Run the frozen T1 stages, retaining all child outputs and actual costs."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
from frozen_adapter import ROOT,check,encode

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run-name",default="t1_local")
    parser.add_argument("--inputs",type=Path,default=ROOT/"data/staged")
    args=parser.parse_args()
    check(args.run_name and all(c.isalnum() or c in "_-" for c in args.run_name),"simple run name")
    output=ROOT/"runs"/args.run_name
    output.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter()
    jobs=[]
    for stage in ("fit","request","deliver","predict","score"):
        wall=time.perf_counter()
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        command=[sys.executable,"-B",str(ROOT/"t1_pipeline.py"),stage,"--output",str(output),
                 "--inputs",str(args.inputs)]
        try:
            completed=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                     timeout=30,check=False,cwd=ROOT)
            after=resource.getrusage(resource.RUSAGE_CHILDREN)
            (output/(stage+".stdout.log")).write_bytes(completed.stdout)
            (output/(stage+".stderr.log")).write_bytes(completed.stderr)
            jobs.append({"stage":stage,"returncode":completed.returncode,
                         "wall_seconds_including_process_startup":time.perf_counter()-wall,
                         "child_cpu_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                         "timeout_seconds":30})
            if completed.returncode!=0:
                raise RuntimeError("stage failed: "+stage)
        except Exception as error:
            (output/"failure.json").write_bytes(encode({"stage":stage,"error_type":type(error).__name__,
                                                        "error":str(error),"completed_jobs":jobs}))
            raise
    result={"scope":"retrospective development; original exposed C remains exposed",
            "finished_at_utc":datetime.now(timezone.utc).isoformat(),
            "jobs":jobs,"total_wall_seconds":time.perf_counter()-start,
            "total_child_cpu_seconds":sum(job["child_cpu_seconds"] for job in jobs),
            "success_means":"pipeline completed and historical control outputs matched; no capability adoption"}
    (output/"run_execution.json").write_bytes(encode(result))
    scores=json.loads((output/"scores.json").read_text())
    print(json.dumps({"run":args.run_name,"wall_seconds":result["total_wall_seconds"],
                      "totals":scores["totals"],"paired_net_differences":scores["paired_net_differences"]},indent=2))
if __name__=="__main__":
    main()
