"""Paired cycles including common encoding and actual FP32 application."""
from itertools import permutations
from pathlib import Path
import json
import statistics
import sys
import time
import slot_hard as h
from slot_hard import active,score,s,check


def clock():
    return time.process_time_ns(),time.perf_counter_ns()


def elapsed(t):
    return [a-b for a,b in zip(clock(),t)]


def run(root):
    e = s.h.Engine(root)
    lock = json.loads((score.HERE/"slot_lock.json").read_bytes())
    table = json.loads((score.HERE/"slot_hard.json").read_bytes())
    out = {}
    for tag in ("0","1"):
        variants = lock["table"][tag]["methods"]
        idx = variants["cone"]["chosen"]
        bp = variants["bp"]["chosen"]
        hashes = dict(bp=variants["bp"]["rows"][bp]["matrix"],
                      **{k:table[tag][idx][k]["matrix"] for k in ("plain","padded")})
        def cycle(order):
            t = clock()
            a,z = s.train(e,tag=="1")
            row = dict(common=elapsed(t),order=order)
            for name in order:
                t = clock()
                if name=="bp":
                    patch,_ = s.fit(e,a,z,"bp",bp)
                else:
                    x,g,w,b = active.problem(e,a,z,*s.MENU["cone"][idx])
                    if name=="padded":
                        b = h.padded(b,len(a.y))
                    patch,_ = active.solve(x,g,e.u,w,b)
                matrix = e.w+e.materialize(patch)
                row[name] = elapsed(t)
                check(s.p.digest(matrix)==hashes[name],"write drift")
            return row
        cycle(tuple(hashes))
        rows = [cycle(order) for order in list(permutations(hashes))*2]
        summary = {}
        for name in hashes:
            summary[name] = {key:[
                statistics.median(r[name][j] for r in rows),
                statistics.median(r[name][j]+r["common"][j] for r in rows),
                sum(r[name][j]<r["bp"][j] for r in rows)]
                for j,key in enumerate(("cpu","wall"))}
        out[tag] = dict(rows=rows,summary=summary)
    return out


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
