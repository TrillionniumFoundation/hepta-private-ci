from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/"action_trajectory"
sys.path.insert(0,str(PRIOR))
from replay import iterate,files,locks
from event import named,key,field,tokens,digest,pack,check
WEATHER=frozenset("weather forecast temperature humidity rainfall radar".split())


def assign(paths):
    app={}
    terms={}
    climate=set()
    for i,t,k,row in iterate(paths,False):
        if i in app:continue
        words=tokens(field(row,"instruction"))
        app[i]=key(named(words))
        terms[i]=key(words)
        if WEATHER.intersection(words):climate.add(i)
    names={app[i] for i in climate if app[i]}
    def reserved(i):
        tag=app[i] or terms[i]
        return i in climate or app[i] in names or not tag or int(tag[:8],16)%5==0
    hold={i for i in app if reserved(i)}
    train=set(app)-hold
    check(not ({app[i] for i in train}&{app[j] for j in hold}-{""}),"application crossing")
    check(not ({terms[i] for i in train}&{terms[j] for j in hold}),"duplicate normalized query")
    return train,hold,climate,dict(total=len(app),development=len(train),reserved=len(hold),weather=len(climate),
        assigned_names=len(set(app.values())-{""}),excluded_names=len({app[i] for i in hold}-{""}),
        assigned_reserved=sum(bool(app[i]) for i in hold),binding=digest(pack(sorted((i,i in hold,i in climate) for i in app))))


def defaults():
    return files(PRIOR/".scratch",HERE.parent/"action_semantic_v2"/".scratch")
