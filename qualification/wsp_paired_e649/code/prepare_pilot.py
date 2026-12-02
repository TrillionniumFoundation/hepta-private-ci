"""One concrete dependency-bound pilot: verify runtime, rebuild fixed edit, run diagnostic."""
import json
import subprocess
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def step(name,argv):
    started=time.time()
    print(json.dumps({"stage":name,"state":"starting","time_unix":started}),flush=True)
    with (ROOT/"logs"/(name+".log")).open("a") as f:
        p=subprocess.run(argv,stdout=f,stderr=subprocess.STDOUT)
    record={"stage":name,"argv":argv,"returncode":p.returncode,
            "start_unix":started,"end_unix":time.time()}
    with (ROOT/"evidence/pilot_preparation_steps.jsonl").open("a") as f:f.write(json.dumps(record)+"\n")
    print(json.dumps(record),flush=True)
    if p.returncode:raise RuntimeError("stage failed; original log retained: "+name)

def main():
    py=str(ROOT/"runtime-venv/bin/python")
    step("runtime-pin",[py,str(ROOT/"code/runtime_pin.py")])
    step("numeric-admission",[py,str(ROOT/"code/check_adapter.py"),"--numeric-only"])
    deadline=time.monotonic()+1800
    while not (ROOT/"evidence/base_download_manifest.json").exists():
        if time.monotonic()>deadline:raise TimeoutError("Original public model download has not completed")
        parts=[p.stat().st_size for p in (ROOT/"models/base").rglob("*.incomplete")]
        print(json.dumps({"stage":"await-original-download","partial_bytes":parts,"time_unix":time.time()}),flush=True)
        time.sleep(30)
    if not (ROOT/"evidence/rebuild_manifest.json").exists():
        step("official-rebuild",[py,str(ROOT/"code/rebuild.py")])
    step("diagnostic-128",[py,str(ROOT/"code/run.py"),str(ROOT/"data/pilot.jsonl"),
         str(ROOT/"pilot/diagnostic-128"),"--kind","diagnostic","--max-tokens","128",
         "--replicates","1","--block-size","1"])
    print("Diagnostic completed. No formal benchmark scored.",flush=True)
if __name__=="__main__":main()

