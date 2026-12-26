"""Retain mapped images until the numerical process retires. No in-process load after release."""
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
from collections import Counter

from quarter_bare import mapped
from sense_prepare import HERE, check, digest, dump, pin
from shift_gate import LOCK, Stream, thresholds
from shift_score import CASES
from stack_live import Stack
from trace_source import rows

GUARD = "a9b13f7979ce0938f2127001fc792b200f541c2875652518417e649ec29b4344"
_USED = False


def worker(order,stack,guard,shift,table):
    global _USED
    check(not _USED and sorted(order)==list("gks"),"one image family per worker")
    _USED = True
    api = None
    owned = []
    try:
        for k in order:
            if k=="g":
                allow = mapped(guard,GUARD,"mixed",owned)["set_wide"]
            elif k=="k":
                select = mapped(shift,LOCK,"shift",owned)["shift_pick"]
            else:
                api = Stack(stack)
        check(len(set(api.fds+owned))==34,"distinct aliases")
        start = api.inventory
        summaries = []
        for _ in range(2):
            check(api.probe()==start["bootstrap"],"borrowed images")
            counts = Counter()
            receipts = bytearray()
            for name,ticket in CASES.items():
                meta = HERE/("shift_"+name+"_orders.json")
                check(digest(meta)==ticket,"orders")
                record = json.loads(meta.read_bytes())
                domain = record["domain"]
                check(thresholds()[domain]==record["edge"],"reference")
                labels = record["models"][domain]["vocabulary"]
                def mask(values):
                    return sum(1<<labels.index(k) for k in values)
                book = mask(["BookRestaurant"]) if "BookRestaurant" in labels else 0
                for stream,item in record["streams"].items():
                    path = table/("orders_"+name)/stream
                    check(digest(path)==item["file"],"stream")
                    state = Stream(select,record["edge"])
                    for i,_,_,a,marks in rows(path):
                        decisions = state.before()
                        check(decisions==marks,"retained history")
                        receipts.extend(decisions)
                        counts["controller"]+=3
                        base = mask(a["base"])
                        for output in ("pair","top","exact","shift"):
                            decision = allow(base,mask(a[output]),book)
                            check(decision in (1,3),"guard")
                            receipts.append(decision)
                            counts["guard"]+=1
                        state.after(len(a["base"])>1)
                        counts["rows"]+=1
                    counts["streams"]+=1
            summaries.append(dict(receipt=pin(receipts),counts=dict(counts)))
        check(summaries[0]==summaries[1],"repetition")
        return dict(repetitions=len(summaries),per_pass=summaries[0],stack=start["lock"],
                    borrowed=start["bootstrap"],libraries=34)
    finally:
        if api is not None:
            api.close()
        for fd in owned:
            os.close(fd)


def regression(*paths):
    results = {}
    for perm in itertools.permutations("gks"):
        key = "".join(perm)
        cmd = [sys.executable,"-B","-E","-s","-S",Path(__file__).resolve(),key,*paths]
        results[key] = json.loads(subprocess.check_output(cmd))
    check(len({dump(v) for v in results.values()})==1,"all cold orders")
    return dict(code=digest(Path(__file__)),orders=sorted(results),report=results["gks"],controller=LOCK,guard=GUARD)


if __name__=="__main__":
    args = [Path(k).resolve() for k in sys.argv[2:]]
    result = regression(*args) if sys.argv[1]=="verify" else worker(sys.argv[1],*args)
    print(json.dumps(result,sort_keys=True,indent=2))
