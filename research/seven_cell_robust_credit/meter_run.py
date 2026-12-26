"""A new invocation per selection and per later use. All saved state is explicit."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from meter_grid import KERNEL
from meter_play import play
from meter_rules import ANCHOR,ARM_COUNT,RULE_COUNT,fit,fixed_rulers,initial,offspring,selection
from meter_source import HERE,ZIP,check,identity,packed,sample
from quarter_bare import mapped

ARMS = range(ARM_COUNT)
RULES = range(RULE_COUNT)


def chain(g):
    state = initial()
    link = ZIP
    for t in range(g):
        action = json.loads((HERE/f"meter_b{t}.json").read_bytes())
        use = json.loads((HERE/f"meter_c{t}.json").read_bytes())
        check(action["before"]==state and action["link"]==link and
              use["action"]==identity(action) and use["g"]==t and
              use["after"]["completed"]==t+1,"prior evidence")
        state = use["after"]
        link = identity(use)
    return state,link


def prepare(folder,g,rank,prior,link):
    train = sample(folder,g,"A")
    models = {str(k):fit(v) for k,v in train.items()}
    rows = sample(folder,g,"B")
    tracks,budget = play(rows,models,"B")
    check(len(rows)==37 and train.keys()==rows.keys(),"assignment")
    b = {}
    for k,(scores,hits,paid,_) in tracks.items():
        pick = [selection(rank,v,ANCHOR,ARMS,scores,prior["arms"],prior["count"]) for v in RULES]
        b[str(k)] = dict(pick=pick,scores=scores,hits=hits,paid=paid)
    return dict(g=g,link=link,kernel=KERNEL,before=prior,programs=fixed_rulers(prior),
                training=identity(train),budget=budget,hia=37*8*12,models=models,meter=b)


def tally(scores,ids):
    sums = [0]*5
    hits = reads = 0
    actions = sha256()
    for k,t in zip(sorted(scores),ids,strict=True):
        series,hit,paid,seq = scores[k]
        sums = [p+v for p,v in zip(sums,series[t],strict=True)]
        hits += hit[t]
        reads += paid[t]
        actions.update(seq[t])
    return dict(week=sums,cost=sum(sums),hits=hits,reads=reads,actions=actions.hexdigest())


def future(folder,g,rank,prior,link):
    data = (HERE/f"meter_b{g}.json").read_bytes()
    action = json.loads(data)
    check(data==packed(action) and action["g"]==g and action["kernel"]==KERNEL and
          action["link"]==link and action["before"]==prior and
          action["programs"]==fixed_rulers(prior),"frozen B")
    rows = sample(folder,g,"C")
    records,budget = play(rows,action["models"],"C")
    arms = [tally(records,[r]*37) for r in ARMS]
    policies = [[action["meter"][str(k)]["pick"][v] for k in sorted(records)] for v in RULES]
    rules = [tally(records,path) for path in policies]
    weekly = [[v//37 for v in r["week"]] for r in rules]
    owner = prior["owner"]
    next_choices = [selection(rank,v,v,offspring(v),weekly,prior["rules"],prior["count"])
                    for v in RULES]
    after = dict(owner=next_choices[owner],completed=g+1,count=prior["count"]+185,
                 arms=[prior["arms"][k]+a["cost"] for k,a in enumerate(arms)],
                 rules=[prior["rules"][k]+a["cost"] for k,a in enumerate(rules)],
                 previous=[a["cost"] for a in rules])
    previous = owner if not g else json.loads((HERE/f"meter_b{g-1}.json").read_bytes())["before"]["owner"]
    def changes(a,b):
        return sum(sum(int(x!=y) for x,y in zip(records[k][3][u],records[k][3][v],strict=True))
                   for k,u,v in zip(sorted(records),policies[a],policies[b],strict=True))
    mirrored = {label:rules[v] for label,v in action["programs"].items()}
    return dict(g=g,action=identity(action),budget=budget,hia=8*4,after=after,
                fixed=arms,learners=rules,applied=mirrored,source=owner,prior_owner=previous,
                successors=next_choices,changed=changes(previous,owner),
                delta=rules[owner]["cost"]-rules[previous]["cost"],
                vs_start=changes(0,owner),weeks=weekly)


def main(folder,native,g,phase):
    check(0<=g<10 and phase in ("B","C"),"phase")
    state,link = chain(g)
    fds = []
    try:
        rank = mapped(native,KERNEL,"meter",fds)["meter_rank"]
        dispatch = prepare if phase=="B" else future
        return dispatch(folder,g,rank,state,link)
    finally:
        while fds:
            os.close(fds.pop())


if __name__=="__main__":
    sys.stdout.buffer.write(packed(main(Path(sys.argv[1]),Path(sys.argv[2]),
                                       int(sys.argv[3]),sys.argv[4])))
