"""Re-execute both single-edit intermediates so attribution needs no extrapolation."""
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json
import sys

from ticket_env import body,need,runtime
from ticket_fit import SEEDS
from ticket_online import HERE,descriptor,name,restore,setup,inspect
from online_run import panel_cases,select,TEST
from ticket_run import outcome


def four(api):
    _,mapper,bench = setup(api)
    lock = json.loads((HERE/"online_lock.json").read_bytes())
    source = {(t[0],len(t[2])):t for e in lock["models"].values()
              if (t:=e["state"])[1]=="pair"}
    need(len(source)==7,"two coordinates per seed")
    choices = {}
    for seed in SEEDS:
        p = dict(source[seed,2][2])
        for n in range(3):
            for subset in combinations(p,n):
                w = {k:p[k] for k in subset}
                desc = descriptor(seed,False,w)
                code = name(desc)
                read = restore(desc,bench,mapper)
                choices[code] = (desc,read)
    report = {"choices":{k:v[0] for k,v in choices.items()},"tests":{}}
    for panel in TEST:
        cases = panel_cases(panel)
        prev = json.loads((HERE/("online_"+panel+".json")).read_bytes())
        need(sha256(body([c.public_key() for c in cases])).hexdigest()==prev["ids"],"panel")
        rows = {}
        for code,(desc,read) in choices.items():
            v = outcome(api,cases,select(read),[])
            row = [v["score"],v["success"],v["trace"]]
            if len(desc[2])!=1:
                need(prev["summary"][code]==row,"replay")
            rows[code] = row
        report["tests"][panel] = dict(ids=prev["ids"],summary=rows)
    return report


if __name__=="__main__":
    print(body(four(runtime(sys.argv[1]))).decode())
