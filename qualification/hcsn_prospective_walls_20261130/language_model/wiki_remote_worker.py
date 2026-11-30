"""Execute four untouched seed-73 CPU fits once on two independent ai395 cores."""
import concurrent.futures
import datetime
import json
import os
from pathlib import Path
import subprocess
import sys


def run(root,arm,core):
    outputs=root/"out";receipt=outputs/f"{arm}-73.json"
    if receipt.is_file():
        return {"arm":arm,"status":"already_complete"}
    cmd=["taskset","-c",str(core),sys.executable,str(root/"src/wiki_train.py"),
         str(root/"data"),str(root/"src/receiver.json"),arm,"73",str(receipt)]
    env={**os.environ,"TMPDIR":str(root/"runtime"),"HIP_VISIBLE_DEVICES":"","CUDA_VISIBLE_DEVICES":"",
         "OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1","MKL_NUM_THREADS":"1"}
    launch=datetime.datetime.now(datetime.timezone.utc).isoformat()
    with (outputs/f"{arm}-73.log").open("a") as log:
        rc=subprocess.run(cmd,env=env,stdout=log,stderr=log).returncode
    report={"arm":arm,"seed":73,"core":core,"launch_utc":launch,"returncode":rc,
            "end_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    if receipt.is_file():
        r=json.loads(receipt.read_text())
        assert r["device"]=="cpu" and r["threads"]==1 and r["cpu_affinity"]==[core]
        assert r["marks"]["8M"]["full_test"]["n"]==1289088
        report["status"]="completed"
    return report


def lane(root,arms,core):
    for arm in arms:
        record=run(root,arm,core)
        report=root/"out"/f"{arm}_driver.json"
        report.write_text(json.dumps(record,indent=2)+"\n")
        print(json.dumps(record),flush=True)
        if record.get("returncode",0):raise RuntimeError(arm)


if __name__=="__main__":
    root=Path(sys.argv[1]).resolve()
    # Distinct physical cores with explicit CPU-only model execution.
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        work=[pool.submit(lane,root,("hybrid","lif"),6),pool.submit(lane,root,("physical","transformer"),10)]
        for f in concurrent.futures.as_completed(work):f.result()
