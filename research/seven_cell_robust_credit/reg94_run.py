"""Measure the HIA readout on the actual serialized models at the frozen seeds."""
from pathlib import Path
import sys
from reg93_memory import rows,fit,restore,mixed
from reg93_edit import edit
from reg93_plan import ORIGINAL,EXTRA,schedule
from reg94_gate import bounds,certificate,load
from lineage_source import check,digest,wire


def part(fn,subjects):
    cells={}
    grid=schedule(6)
    for seed in subjects:
        data=rows(seed)[:32]
        group=sorted(data[:24])+sorted(data[24:])
        parent=restore(fit(group[:24],seed))
        revised,proof=edit(group,seed,parent)
        check(revised is not None)
        models=[revised,restore(mixed(group,seed,parent,grid))]
        cells[seed]=[certificate(fn,c,group) for c in models]
    summary={}
    for i,name in enumerate(("edit","mix6")):
        records=[r[i] for r in cells.values()]
        counts=[[sum(r["counts"][j][k] for r in records) for k in range(3)] for j in range(2)]
        summary[name]=dict(cases=len(subjects),mac=sum(r["mac"] for r in records),
                           pairs=sum(r["pairs"] for r in records),counts=counts,
                           peak=max(r["peak"] for r in records),bound=max(r["max_bound"] for r in records),
                           failures=[s for s,r in cells.items()
                                     if r[i]["counts"]!=[[24,24,24],[8,8,8]]])
    return dict(summary=summary,sequence=digest(cells),rows=cells)


if __name__=="__main__":
    handles=[]
    fn=load(Path(sys.argv[1]),handles)
    obj=dict(boundary=bounds(*fn),original=part(fn,ORIGINAL),replication=part(fn,EXTRA))
    sys.stdout.buffer.write(wire(obj))
