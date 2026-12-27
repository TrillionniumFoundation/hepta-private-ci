"""Run original-matching A/B locks then retrospective T2 scoring, retaining failures."""
import argparse
from datetime import datetime,timezone
import json
import resource
import subprocess
import sys
import time
from frozen_temporal import ROOT,check,save

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run-name",default="t2_local")
    args=parser.parse_args()
    check(args.run_name and all(c.isalnum() or c in "_-" for c in args.run_name),"run name")
    output=ROOT/"runs"/args.run_name
    check(not output.exists(),"new output directory")
    jobs=[];started=time.perf_counter()
    for stage in ("fit_t2","score_t2"):
        before=resource.getrusage(resource.RUSAGE_CHILDREN);wall=time.perf_counter()
        try:
            result=subprocess.run([sys.executable,"-B",str(ROOT/(stage+".py")),"--run-name",args.run_name],
                                  capture_output=True,timeout=90,cwd=ROOT,check=False)
            after=resource.getrusage(resource.RUSAGE_CHILDREN)
            output.mkdir(parents=True,exist_ok=True)
            (output/(stage+".stdout.log")).write_bytes(result.stdout)
            (output/(stage+".stderr.log")).write_bytes(result.stderr)
            jobs.append({"stage":stage,"returncode":result.returncode,"wall_seconds":time.perf_counter()-wall,
                         "child_cpu_seconds":after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime})
            if result.returncode:
                raise RuntimeError(stage+" failed")
        except Exception as error:
            output.mkdir(parents=True,exist_ok=True)
            save(output/"failure.json",{"error_type":type(error).__name__,"error":str(error),"jobs":jobs})
            raise
    record={"scope":"retrospective development; exact legacy reference plus fixed T2 mechanisms",
            "finished_at_utc":datetime.now(timezone.utc).isoformat(),"jobs":jobs,
            "total_wall_seconds":time.perf_counter()-started,
            "total_child_cpu_seconds":sum(row["child_cpu_seconds"] for row in jobs),
            "native_hia_calls":0,"new_agentd_acknowledgements":0,"fresh_confirmation":False,
            "success_means":"execution and exact historical validation; no adoption or RSI claim"}
    save(output/"run_execution.json",record)
    scores=json.loads((output/"scores.json").read_text())
    print(json.dumps({"execution":record,"means":scores["means_by_cohort_and_start"]},indent=2))
if __name__=="__main__":
    main()
