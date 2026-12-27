"""Repeat the complete public digits protocol for four more stratified partitions."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

import digits

def one(seed):
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as directory:
        code = ("import sys;sys.path.insert(0,sys.argv[1]);"
                "import digits;digits.SPLIT=int(sys.argv[2]);digits.run()")
        p = subprocess.run([sys.executable, "-B", "-c", code, str(here), str(seed)],
                           cwd=directory, check=True, text=True, capture_output=True)
        return json.loads(p.stdout)

def main():
    seeds = list(range(19190,19195))
    with ThreadPoolExecutor(max_workers=2) as pool:
        reports = list(pool.map(one, seeds))
    compact = {}
    for case in reports[0]:
        compact[case] = c = {}
        for method in reports[0][case]:
            if method.startswith("base"):
                c[method] = [r[case][method] for r in reports]
                continue
            x = [r[case][method] for r in reports]
            d = [v["mean_pp"] for v in x]
            c[method] = dict(delta_pp=d, mean_pp=mean(d),
                             passed=sum(v["passed"] for v in x),
                             worse=sum(v["worse"] for v in x))
    print(json.dumps(dict(splits=seeds, seeds=digits.SEEDS, results=compact), indent=2))

if __name__ == "__main__":
    main()
