"""Reconcile unrounded process counters with batch membership, without converting time to speedup claims."""
from collections import Counter
from pathlib import Path
import sys,json
from lineage_source import wire,digest,check

ORDER="preparing prepared start fixture attached decision label dispatched memory observed start fixture attached decision start fixture attached decision B label dispatched memory observed B2 label dispatched memory observed start fixture attached decision C label dispatched memory observed closed recovered".split()


def read(name):
    return json.loads(Path(name+".json").read_bytes())


def audit():
    rows=read("reg96_clocks_a")+read("reg96_clocks_b")
    check(digest(rows)=="56eae1b9648481b5b99ddc22ba5cc288de38f3ca5cfd1c7fc3bba7fb64ea80cc")
    timing=read("reg96_paired")
    by=[Counter(),Counter()]
    windows=[]
    for ix,(row,summary) in enumerate(zip(rows,timing["formal"],strict=True)):
        actor=read(f"reg96_batch{ix}_actor")["actor"]
        check(row["label"]==summary["label"]==f"Sk96Batch{ix}" and digest(actor)==row["actor"])
        check(row["hz"]==100 and len(row["groups"])==16)
        check([key for key,y in actor[1][2][1]]==[r[0] for r in row["groups"]])
        check(all(v["pids.events"]=="max 0" for v in row["profiles"].values()))
        check(int(row["profiles"]["end"]["pids.peak"])<=256)
        increments=Counter()
        for k,h,series in row["groups"]:
            check(len(h)==64 and [r[0] for r in series]==ORDER)
            prev=[0]*4
            for ix2,(name,*times) in enumerate(series):
                check(len(times)==4 and all(type(x) is int and x>=y for x,y in zip(times,prev,strict=True)))
                diff=sum(times)-sum(prev)
                increments[name]+=diff
                increments["through_first_b" if ix2<=18 else "after_first_b"]+=diff
                prev=times
            increments["workers"]+=sum(prev)
        check(increments["through_first_b"]+increments["after_first_b"]==increments["workers"])
        check(sum(increments[k] for k in set(ORDER))==increments["workers"])
        by[summary["variant"]].update(increments)
        windows.append(dict(ticks=dict(increments),cgroup_us=summary["cpu_us"],
                       residual_us=summary["cpu_us"]-increments["workers"]*10000))
    return dict(hz=100,each=windows,combined_ticks=list(map(dict,by)))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(audit()))
