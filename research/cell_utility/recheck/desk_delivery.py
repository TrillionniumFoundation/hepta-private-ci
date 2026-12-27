"""Generate the synthetic SDK payload or check an aggregate against a fresh replay."""
import json
from pathlib import Path
import sys
from .desk_history import policies
from .desk_fit import INDEX,HERE,episodes,collect
from .wide_archive import body,digest
from .wide_peer import need


def prepare(a,fixture,d):
    tables = policies(a,fixture,d)["set-77"]
    return json.loads(body(dict(words=[s[1:] for s in d["words"]],tables=tables)))


def check(req,run):
    need(run["runtime"]=="0.30.0" and run["dependency"]=="3.76.1" and
         run["input"]==digest(req) and run["smoke"] is False,"environment")
    need(run["payments"] is run["remote_model"] is False,"local only")
    ref = json.loads((HERE/"desk_history.json").read_bytes())
    cases = edits = ok = 0
    for panel,k in enumerate(("length","novel")):
        for t,arm in enumerate(("plain","both")):
            rows = []
            for group,path in episodes(k):
                actions,events,history = [],[],set()
                total,cursor = 0,43
                for idx,want in path:
                    a = int(req["tables"][t][idx])
                    if t and a in history:
                        a = 4
                    actions.append(a)
                    if a==4:
                        break
                    history.add(a)
                    nxt = 1+(cursor*29+41*a+7)%997
                    amount = 1+(cursor+23*a)%101
                    events.append([a,cursor,nxt,amount])
                    cursor = nxt
                    total += amount
                    if a!=want:
                        total = -1
                        break
                rows.append([actions,events,total,a==want])
            r = run["results"][arm+str(panel)]
            locked = ref["panels"][k]["arms"]["set-77"][arm]
            need(len(rows)==r["count"]==576 and r["ns"]>0 and digest(rows)==r["digest"],"receipt")
            need(r["calls"]==locked["calls"] and r["groups"]==locked["groups"] and
                 r["wins"]==locked["hits"],"path and cost")
            cases += len(rows)
            edits += r["calls"]
            ok += r["wins"]
    need(len(run["results"])==4,"extra")
    return dict(runners=cases,tool_calls=edits,completed=ok,transcripts_match=True)


if __name__=="__main__":
    req = prepare(*collect(*sys.argv[1:6]))
    if len(sys.argv)==6:
        print(body(req).decode())
    else:
        print(json.dumps(check(req,json.loads(Path(sys.argv[6]).read_bytes())),indent=2,sort_keys=True))
