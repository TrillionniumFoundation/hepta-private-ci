"""Check clocks and match all runs against the prior per-seed state commitments."""
from pathlib import Path
import sys,json
from lineage_source import check,digest,wire


def read(name):
    return json.loads(Path(name+".json").read_bytes())


def run():
    pins=[[r[0],r[3]] for j in range(4) for r in read(f"reg98_fresh{j}")]
    check([s for s,_ in pins]==list(range(20259,20387)))
    report={"pins":digest(pins)}
    for name in ("r","p"):
        host=read("reg99_"+name)
        initial=read("reg98_timing_"+name)["fresh"]
        check(len(host["runs"])==3 and host["threads"]==1)
        totals=[]
        for entry in host["runs"]:
            stages=entry["stage"]
            check(entry["pins"]==report["pins"] and sorted(map(int,stages))==list(range(24,65,8)))
            for k,r in stages.items():
                check(len(r)==12 and all(type(x) is int and x>=0 for x in r))
                for j in (0,1):
                    elapsed,wall,peak=r[3*j:3*j+3]
                    center,upper,next_max=r[6+3*j:9+3*j]
                    if k=="24" and j==1:
                        check(elapsed==wall==peak==center==upper==next_max==0)
                        continue
                    check(wall>0 and 0<center<=upper<=next_max<=peak)
                    check(58*center+5*upper+next_max+peak<=elapsed<=64*center+58*upper+5*next_max+peak)
            totals.append([sum(r[i] for r in stages.values()) for i in (0,1,3,4)])
        report[name]=dict(cpu_initial=[initial["trial"]+initial["convert"],initial["adam"]],
                          runs=totals,all_lower=all(x<z for x,y,z,w in totals))
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
