"""Single estimation run on the first 26 list clusters, after numerical forecast lock."""
from pathlib import Path
import os
import json
import time

import numpy as np

from lombard_source import GROUPS, digest, save, check
from lombard_blind import coverage, collect, initialize, predict
from lombard_value import paired_results, statistics
from lombard_lock import verify
from late_eval import arrays


def run():
    begin = time.monotonic()
    path = Path("lombard-trial.json")
    check(not path.exists(),"fresh")
    verify()
    receipt = json.loads(Path("lombard-blind.json").read_bytes())
    check(all(digest(Path(k)) == v for k,v in receipt["sources"].items()),"forecast sources")
    raw, positions, records = collect(Path(os.environ["LOMBARD"]))
    check(coverage(records)==receipt["input"],"cohort")
    units = initialize()
    settled = predict(units,raw)
    check(settled == receipt["forecasts"],"forecasts changed after restoring labels")
    data = arrays(units,raw)
    check(settled["missing"] == data[-1],"fallback support")
    gap = 0.
    clusters = []
    n = count = 0
    for group in GROUPS:
        speakers = []
        for who in group:
            strata = []
            for cond in ("p","l"):
                for angle in (0,1):
                    ids = positions[(who,cond,angle)]
                    prices,err = paired_results(data,ids)
                    gap = max(gap,err)
                    n += len(ids)
                    count += prices.size
                    strata.append(prices)
            speakers.append(np.stack(strata))
        clusters.append(np.mean(speakers,axis=0))
    check(n == len(raw) == 2*receipt["input"]["available"] and count==3240,"completeness")
    tests = statistics(np.stack(clusters))
    verify()
    sources = {k:digest(Path(k)) for k in ("lombard-blind.json","lombard-lock.json","lombard_trial.py")}
    save(path,dict(sources=sources, masked_match=True, rows=n, verified_values=count,
                  independent_error=gap, tests=tests, seconds=time.monotonic()-begin))
    print(n,count,gap,tests["eligible"],flush=True)


if __name__ == "__main__":
    run()
