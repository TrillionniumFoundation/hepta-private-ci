"""Compare stopping scores at matched shapes and return per-device and panel gaps."""
from fractions import Fraction as Q
import json

from . import train as r

s,x,check,p,t,m,prev = r.s,r.x,r.check,r.p,r.t,r.m,r.prev
old = prev.old
MAIN = "dynamic_244_compensated"
ORIGINAL = "dynamic_244_original"


def crossings(first,prior):
    check(len(first)==len(prior))
    pos = lambda v: v if v else m.N+1
    delta = [pos(u)-pos(v) for u,v in zip(first,prior,strict=True)]
    return dict(earlier=sum(v<0 for v in delta),later=sum(v>0 for v in delta),same=delta.count(0),
                gained=sum(u>0 and v==0 for u,v in zip(first,prior,strict=True)),
                lost=sum(u==0 and v>0 for u,v in zip(first,prior,strict=True)))


def group(trial,category,records,archive,prior):
    rows = {key:[] for key in records[0]}
    original = {key:[] for key in m.r.FIXED}
    margins = []
    for j,(panel,session) in enumerate(zip(records,archive,strict=True)):
        profiles,order = t.setup(trial,category,j)
        check(session["binding"]==t.digest(profiles,order))
        margins.extend(old.gain(*pair) for pair in profiles)
        for key in rows:
            rows[key].extend(panel[key]["first"])
        for key in original:
            original[key].extend(session["selected"]["records"][key]["first"])
    data,values = {},{}
    for key,stops in {**original,**rows}.items():
        result,pay = prev.metrics(stops,margins,None)
        if key in rows:
            form,rate,kind = key.split("_")
            result["vs_previous"] = crossings(stops,original[f"fixed_{rate}"])
            result["vs_grid"] = crossings(stops,rows[f"{form}_{rate}_original"])
            if kind==s.COARSE:
                check(result["within"]==prior["data"][f"{form}_first_{rate}"]["within"])
        data[key] = result
        values[key] = pay
    check(data[prev.BASELINE]["within"]==prior["data"][prev.BASELINE]["within"])
    pairs = {}
    for key in rows:
        form,rate,kind = key.split("_")
        against = [f"fixed_{rate}",f"{form}_{rate}_original",f"flat_{rate}_{kind}"]
        pairs[key] = {name:old.comparison(values[key],values[name],0) for name in against if name!=key}
    return dict(data=data,pairs=pairs,users=len(margins),events=len(margins)*m.N,
                teacher_cost=prior["teacher_cost"],additional_calls=0,additional_payload=0)


def run():
    raw = (r.HERE/"selection.json").read_bytes()
    selected = json.loads(raw)
    check(selected["files"]==r.identity())
    _,score,(trial,_,archive) = r.sources()
    results = {name:group(trial,name,selected["panels"][name],archive["panels"][name],score["classes"][name])
               for name in t.CONDITIONS}
    main = results[t.HIDDEN]["pairs"][MAIN]
    check(r.identity()==selected["files"] and (r.HERE/"selection.json").read_bytes()==raw)
    return dict(selection=x.digest(raw),classes=results,vs_original=Q(main[ORIGINAL]["delta"])>0,
                vs_previous=Q(main[prev.BASELINE]["delta"])>0)


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True))
