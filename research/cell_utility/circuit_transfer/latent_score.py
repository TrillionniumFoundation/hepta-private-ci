"""Evaluate only previously selected factors on separate public test tasks."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

import latent_controls as q
from latent_controls import check,l,lf,st,TOPICS,EXT,ALL
from latent import TARGETS

METHODS = lf.BASE+ALL+("selected",)


def trained(tape,topic,original,extra):
    t = l.training(tape,topic)
    models = lf.benchmarks(t)
    for name,uv in models.items():
        check(lf.stamp(uv)==original["models"][name],"direct")
    for name in ALL:
        record = (extra if name in EXT else original)["paths"][name]
        seed,lr,stop = record["chosen"]
        iterator = (q.path(t.x,t.y,name,seed,lr,stop) if name in EXT else
                    l.fit(t.x,t.y,name=="relu",seed,lr,stop))
        step,weights = list(iterator)[-1]
        ref = record["hash"] if name in EXT else original["models"][name]
        check(step==stop and lf.stamp(weights)==ref,"selected model")
        models[name] = weights
    return t,models


def one(data,topic,teacher,train,models,best):
    x,y,lengths = l.evaluate_input(data,topic,teacher,train,2)
    values = {}
    audit = sha256()
    for key in METHODS[:-1]:
        if key in ALL:
            scored = q.evaluate(x,y,lengths,models[key],teacher,key)
        else:
            name = key+(str(teacher) if key.startswith("solo") else "")
            scored = l.measure(x,y,lengths,models[name],teacher,joint=key.startswith("joint"))
        for a in scored:
            audit.update(a.pop().encode("ascii"))
        values[key] = scored
    values["selected"] = values[best]
    check(values["jointFull"][1]==values["pooledFull"][1],"marginal prediction")
    return dict(episode=len(lengths),positions=len(y),tools=int((y>0).sum()),
                unknown=int((y>=len(train.names)).sum()),score=values,digest=audit.hexdigest())


def summarize(rows):
    result = []
    for task in TOPICS:
        for teacher in TARGETS:
            panels = [rows["/".join([task,teacher,c])] for c in "abcd"]
            mean = {name:[str(sum(Q(p["score"][name][j][0]) for p in panels)/4) for j in (0,1)]
                    for name in METHODS}
            passes = {m:all(Q(mean["joint16"][i])>=Q(mean[m][i]) for i in (0,1))
                      for m in ("linear","relu","selected")}
            result.append(dict(topic=task,teacher=teacher,score=mean,passes=passes))
    average = {m:str(sum(Q(x) for g in result for x in g["score"][m])/12) for m in METHODS}
    ok = {m:all(g["passes"][m] for g in result) and Q(average["joint16"])>Q(average[m])
          for m in ("linear","relu","selected")}
    return dict(groups=result,passed=ok["linear"] and ok["relu"],supplement=ok["selected"],
                means=average)


def locks():
    return [json.loads((l.HERE/("latent_"+n+".json")).read_bytes()) for n in ("lock","controls")]


def run(folder):
    tape = st.read(folder/"pub80a")
    panels = {c:st.read(folder/("pub80"+c)) for c in "abcd"}
    old = json.loads((l.HERE/"symbol_score.json").read_bytes())
    for p,v in zip(panels.values(),old["panels"],strict=True):
        check(st.identify(p)==v["corpus"],"source")
    first,second = locks()
    rows = {}
    for topic in TOPICS:
        t,models = trained(tape,topic,first[topic],second[topic])
        for i,name in enumerate(TARGETS):
            for c,data in panels.items():
                rows["/".join([topic,name,c])] = one(data,topic,i,t,models,second[topic]["selected"])
    return dict(panels=rows,**summarize(rows),production=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
