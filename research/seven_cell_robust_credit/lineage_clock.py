"""No-network check of phase boundaries, public schema and label timing."""
from datetime import timedelta
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

from lineage_source import GEN,SITES,ORIGIN,WEEK,check,dates,events,filename,read,wire


def test():
    intervals=[]
    site=next(iter(SITES))
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        for g in GEN:
            for phase in ("AB","C"):
                a,b=dates(g,phase)
                intervals.append([a.isoformat(),b.isoformat()])
                check(a.weekday()==b.weekday()==0 and b-a==(8 if phase=="AB" else 3)*WEEK)
                lines=["date,"+SITES[site]]
                for j in range((b-a).days*24):
                    t=a+timedelta(hours=j)
                    v=(0,20,41,41)[((t-ORIGIN)//WEEK)%4]
                    lines.append(t.isoformat()+".000,"+str(v)+".0")
                raw=("\n".join(lines)+"\n").encode()
                (path/filename(site,g,phase)).write_bytes(raw)
                v,meta=read(raw,site,g,phase)
                check(len(v)==(b-a).days*24)
                dup,meta=read(raw+(lines[1]+"\n").encode(),site,g,phase)
                check(a not in dup and meta["duplicates"]==1)
            learn=events(path,site,g)
            allrows=events(path,site,g,path)
            check(list(learn)==["A","B"] and all(learn[k]==allrows[k] for k in learn))
            check([sum(map(len,v)) for v in allrows.values()]==[336,504,504])
            check(allrows["A"][0][0][1]==0 and allrows["C"][-1][-1][1]==1)
            if g==1:
                check(allrows["A"][0][0][2:]==(0,1,0))
                check(allrows["C"][0][0][2:]==(1,0,1))
    check(all(x[1]==y[0] for x,y in zip(intervals,intervals[1:])))
    return dict(intervals=intervals,full_per_site=4*(336+504+504))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(test()))
