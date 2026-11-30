"""Repeat cold processes on every pair that passed the sealed common quality floor."""
import json
from pathlib import Path
import random
import statistics
import subprocess
import sys
import time

def main():
    folder=Path(__file__).resolve().parent
    data=Path(sys.argv[1]).resolve()
    first=json.loads((folder/"results.json").read_text())
    index={(r["dataset"],r["seed"],r["method"]):r for r in first}
    keys=sorted({(r["dataset"],r["seed"]) for r in first})
    def passed(row):
        return row["held"]["accuracy"]>=.75 and row["held"]["nll"]<=1.25
    keys=[key for key in keys if all(passed(index[(*key,m)]) for m in ("direct","BP"))]
    output=[]
    trials=[(name,seed,repeat) for name,seed in keys for repeat in range(10)]
    random.Random(89233).shuffle(trials)
    for name,seed,repeat in trials:
        times={}
        methods=("direct","BP") if repeat%2==0 else ("BP","direct")
        for method in methods:
            start=time.perf_counter()
            proc=subprocess.run(["node",str(folder/"fit.cjs"),str(data),name,method,str(seed)],capture_output=True,check=True)
            times[method]=time.perf_counter()-start
            row=json.loads(proc.stdout)
            assert row["held"]==index[(name,seed,method)]["held"]
        output.append(dict(dataset=name,seed=seed,repeat=repeat,first=methods[0],seconds=times))
    Path(sys.argv[2]).write_text(json.dumps(output,indent=2)+"\n")
    for name,seed in keys:
        pairs=[r["seconds"] for r in output if (r["dataset"],r["seed"])==(name,seed)]
        ratios=[p["BP"]/p["direct"] for p in pairs]
        print(name,seed,statistics.median(ratios),sum(x>1 for x in ratios))
if __name__=="__main__":
    main()
