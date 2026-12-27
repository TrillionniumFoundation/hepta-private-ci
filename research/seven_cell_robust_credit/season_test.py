"""End-to-end offline qualification with synthetic new panels only."""
from datetime import datetime,timedelta
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from threadpoolctl import threadpool_limits

import season_feed as feed
import season_run as act
import season_grade as judge
from season_market import check,wire,meta


def simulate(root,hour,native,gepa):
    known = {}
    original = act.file
    def data(name):
        return known[name] if name in known else original(name)
    act.file = judge.file = data
    out = []
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        for index in range(2):
            home = work/str(index)
            home.mkdir()
            if index:
                known["season_plan_1"] = act.run("plan",root,hour,native,gepa,index,work)
            plan = work/f"plan{index}"
            plan.write_bytes(wire(data(f"season_plan_{index}")))
            for j,(k,columns) in enumerate(sorted(feed.FIELDS.items())):
                start = datetime(2026,1+2*index,1)
                lines = [",".join(columns)]
                for h in range(24*24 if j!=0 else 0):
                    stamp = (start+timedelta(hours=h)).isoformat()+".000"
                    lines.append(f"{stamp},{(h*h+24*j+13*index)%127}")
                if j==1:
                    lines.append(lines[-1])
                (home/(k+".csv")).write_text("\n".join(lines)+"\n")
            known[f"season_panel_{index}"] = feed.fetch(work,index,plan)
            action = act.run("apply",root,hour,native,gepa,index,work)
            known[f"season_actions_{index}"] = json.loads(wire(action))
            released = judge.settle(root,hour,native,index,work)
            known[f"season_score_{index}"] = json.loads(wire(released))
            check(len(released["table"])==7)
            out.append([released["samples"],released["reads"],released["active"],released["choice"]["log"]["calls"]])
            with (home/"choices").open("ab") as f:
                f.write(b" ")
            try:
                judge.settle(root,hour,native,index,work)
            except ValueError:
                pass
            else:
                raise ValueError("changed prediction accepted")
    # The meta rule can change the selector or abstain depending on observed gains.
    trace = dict(active="guard",choice=dict(choices=dict(guard=0,gepa=1,minimum=0,recent=0)),
                 table={"test":[[3,5,1],[4,4,1]]})
    check(meta([trace])[1]=="gepa")
    trace["table"]["test"][1][0] = 2
    check(meta([trace])[1]=="guard")
    return dict(synthetic=out,corrupt=2,selector_controls=2)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(simulate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
