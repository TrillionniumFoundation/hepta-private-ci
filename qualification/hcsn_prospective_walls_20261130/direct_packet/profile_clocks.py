"""Ten alternated cold-process pairs on every predeclared sender/dataset."""
from pathlib import Path
import itertools
import json
import random
import subprocess
import sys
import time


def main():
    here=Path(__file__).resolve().parent
    data=Path(sys.argv[1]).resolve()
    original=json.loads(Path(sys.argv[2]).read_text())
    lookup={(r["dataset"],r["seed"],r["profile"]):r for r in original}
    cases=sorted({(r["dataset"],r["seed"]) for r in original})
    jobs=list(itertools.product(cases,range(10)))
    random.Random(31533).shuffle(jobs)
    clocks=[]
    for (dataset,seed),trial in jobs:
        modes=("oldhead","profile") if trial%2==0 else ("profile","oldhead")
        record={"dataset":dataset,"seed":seed,"trial":trial,"first":modes[0],"cold":{},"fit":{}}
        for mode in modes:
            start=time.perf_counter()
            p=subprocess.run(["node",str(here/"profile_head.cjs"),str(data),dataset,mode,str(seed)],
                             check=True,capture_output=True)
            record["cold"][mode]=time.perf_counter()-start
            out=json.loads(p.stdout)
            ref=lookup[dataset,seed,mode=="profile"]
            assert out["held"]==ref["held"] and out["train"]==ref["train"] and out["selected"]==ref["selected"]
            record["fit"][mode]=out["fit_score_seconds"]
        clocks.append(record)
    Path(sys.argv[3]).write_text(json.dumps(clocks,sort_keys=True,indent=2)+"\n")


if __name__=="__main__":
    main()
