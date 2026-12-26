"""Alternate solver order, count both float edits and decision disagreements."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import time
import numpy as np

import slot_fast as f
import slot_fit as s
from slot_score import HERE,PIN


def compare(e,a,z,val,i,tag,slow,fast):
    patches,edits,results = {},{},{}
    names = ("original","pivot")
    order = names if (i+tag)%2==0 else names[::-1]
    for name in order:
        t,c = time.perf_counter_ns(),time.process_time_ns()
        if name=="original":
            patch,stats = s.fit(e,a,z,"cone",i)
        else:
            x,g,w,b = f.problem(e,a,z,*s.MENU["cone"][i])
            patch,stats = f.solve(x,g,e.u,w,b)
            r = b-s.sc.gaps(x@e.materialize(patch),e.u,w)
            stats.update(train_after=float(r[:len(a.y)].max()),old_after=float(r[len(a.y):].max()))
        d = e.materialize(patch)
        wt = e.w+d
        cpu,wall = time.process_time_ns()-c,time.perf_counter_ns()-t
        stamp = s.p.digest(wt)
        s.check(stamp==(slow if name=="original" else fast)["matrix"],"reproduction")
        patches[name],edits[name] = patch,d
        results[name] = dict(cpu_ns=cpu,wall_ns=wall,hash=stamp,
            nonzero=int(np.count_nonzero(d)),train=stats["train_after"],protect=stats["old_after"],
            primal=stats["primal"],dual=stats["dual"],rounds=len(stats["steps"]))
    left,right = [edits[m] for m in names]
    diff = left-right
    choices,raw = [],{}
    for pane,batch in (("train",a),("old",z),("selection",val.batch)):
        lo,hi = [batch.logits(d,e.u) for d in (left,right)]
        raw[pane] = int(np.count_nonzero(lo.argmax(1)!=hi.argmax(1)))
        if pane=="selection":
            for cut in range(4):
                u,v = [val.map(e,q,cut)[1] for q in (lo,hi)]
                choices.append(int(np.count_nonzero(u!=v)))
    return dict(idx=i,first=order[0],models=results,top=raw,actions=choices,
                different=int(np.count_nonzero(diff)),maximum=float(abs(diff).max()),
                norm=float(np.linalg.norm(diff)),proposal=float(abs(patches[names[0]]-patches[names[1]]).max()))


def run(root):
    data = (HERE/"slot_lock.json").read_bytes()
    s.check(sha256(data).hexdigest()==PIN,"lock")
    lock = json.loads(data)
    stored = json.loads((HERE/"slot_fast.json").read_bytes())
    e = s.h.Engine(root)
    result = {}
    for tag in (0,1):
        a,z = s.train(e,bool(tag))
        val = s.Inputs(e,s.text.examples("selection",("air",)),bool(tag))
        rows = []
        for i in range(8):
            slow = lock["table"][str(tag)]["methods"]["cone"]["rows"][i]
            row = compare(e,a,z,val,i,tag,slow,stored[str(tag)][i])
            rows.append(row)
            print(tag,i,row["different"],row["top"],row["actions"],
                  [x["cpu_ns"] for x in row["models"].values()],file=sys.stderr,flush=True)
        result[str(tag)] = rows
    return result


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
