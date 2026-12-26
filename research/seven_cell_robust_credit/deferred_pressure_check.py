"""Check separate PSI diagnostics after the strict timed runs."""
import json

from cache_tasks import require
from deferred_compare import PINS,read,BLOCKS


def review(mode):
    obs = read(f"pressure_{mode}")
    require(obs["mode"]==mode and obs["receipt"]==PINS[mode] and
            obs["binary"]==read("opt2_build")["sha"],"receipt")
    columns = obs["columns"]
    require(columns==["wall_ns","usage_us","throttled_us","periods","throttles",
                      "cpu_some_us","io_some_us","memory_some_us","io_full_us","memory_full_us"],"columns")
    require(len(obs["spans"])==len(obs["intervals"])==8,"slots")
    matrix = {k:[0,0] for k in BLOCKS}
    for span,slots in zip(obs["spans"],obs["intervals"],strict=True):
        require(span==[sum(v) for v in zip(*slots,strict=True)],"span")
        for label,row in zip(BLOCKS,slots,strict=True):
            require(len(row)==len(columns) and min(row)>=0,"row")
            for j in (0,1):
                matrix[label][j] += row[j]
    require(matrix==obs["totals"],"reduction")
    ranges = {k:[min(v),max(v)] for k,v in zip(columns,zip(*obs["spans"],strict=True),strict=True)}
    return dict(filesystem=obs["filesystem"],range=ranges,diagnostic_timely=sum(v[0]<=4000000000
                for v in obs["spans"]))


if __name__=="__main__":
    print(json.dumps({k:review(k) for k in PINS},sort_keys=True,indent=2))
