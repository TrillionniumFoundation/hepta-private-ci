"""Attribute coarse process CPU ticks from the same 74 paired signed tasks."""
import json
from hashlib import sha256
from pathlib import Path
import re
import sys

from lineage_source import check,digest,wire
from reg72_contract import ids


ROOT=Path(__file__).resolve().parent
TICK_PATH="reg74_ticks.json"
MARKS=["preparing","prepared","start","fixture","attached","decision","label","dispatched","memory",
       "observed","start","fixture","attached","decision","start","fixture","attached","decision",
       "B","label","dispatched","memory","observed","B2","label","dispatched","memory","observed",
       "start","fixture","attached","decision","C","label","dispatched","memory","observed","closed","recovered"]


def recover(groups):
    output=[]
    used=set()
    for label,rows in groups:
        suffix=label.removeprefix("Sk72")
        filename={"DryA":"two","DryB":"eight","DryC":"sixteen"}.get(suffix,"batch"+suffix[-1])
        record=json.loads((ROOT/("reg72_"+filename+".json")).read_bytes())
        relay=record["relay"]
        status=relay["status"]["actor"]
        check(relay["complete"] and relay["label"]==label and relay["images"])
        check(set(rows)==set(ids(relay["ix"])) and not used.intersection(rows))
        used.update(rows)
        all_ticks=[]
        for name,(pin,raw) in rows.items():
            check(re.fullmatch("[a-f0-9]{64}",pin))
            check(re.fullmatch("[a-f0-9]{156}",raw))
            all_ticks.append([sum(int(x,16) for x in raw[i:i+4]) for i in range(0,len(raw),4)])
        ticks=list(map(sum,zip(*all_ticks,strict=True)))
        cost=status["after"]["usage_usec"]-status["before"][1]["usage_usec"]
        by_name={k:sum(v for k0,v in zip(MARKS,ticks,strict=True) if k0==k) for k in set(MARKS)}
        check(sum(ticks)==sum(by_name.values()))
        receipt=record["actor"]
        check([x[2][0] for x in receipt]==["ready","batch","B","B","B2","B2","C","C","done","end"])
        edge=[0,19,24,33,39]
        times=[receipt[i][0] for i in (1,2,4,6,8)]
        output.append(dict(label=label,samples=len(rows),ticks=ticks,names=by_name,delta_us=cost,
                           unassigned_us=cost-sum(ticks)*10000,
                           stage_ticks=[sum(ticks[i:k]) for i,k in zip(edge,edge[1:])],
                           stage_ns=[b-a for a,b in zip(times,times[1:])],
                           cpu_headroom_us=1025000-cost))
    check(len(used)==74 and len(output)==9)
    return output


def verify(folder,groups):
    for label,rows in groups:
        for name,(pin,raw) in rows.items():
            path=folder/label/(name+".log")
            content=path.read_bytes()
            check(sha256(content).hexdigest()==pin)
            series=[l.split() for l in content.decode().splitlines() if l.strip().startswith("ACCOUNT ")]
            check([v[1] for v in series]==MARKS)
            previous=[0]*4
            result=""
            for line in series:
                now=[int(v) for v in line[2:]]
                check(len(now)==4)
                for x,y in zip(now,previous,strict=True):
                    check(0<=x-y<16)
                    result+=format(x-y,"x")
                previous=now
            check(result==raw and not path.with_suffix(".err").read_bytes())


if __name__=="__main__":
    data=json.loads((ROOT/TICK_PATH).read_bytes())
    check(data["marks"]==MARKS and data["hz"]==100)
    if len(sys.argv)==2:
        verify(Path(sys.argv[1]),data["groups"])
    rows=recover(data["groups"])
    sys.stdout.buffer.write(wire(dict(source=digest(data),records=rows)))
