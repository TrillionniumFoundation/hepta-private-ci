"""Decompose achievable savings into missed opportunities and excess alarms."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys

from ..student_teacher_crossfrontier import mass as prev
from ..student_teacher_crossinformation import solve as info
from . import actions as act

s,h,r,check,HERE = prev.s,act.h,act.r,act.check,act.HERE
PRIMARY = "1/three"


def split(x,y,rate):
    check(x>=0 and y>=0 and 0<=rate<=1)
    delta = 4*x-y
    ceiling = max(delta,F(0))
    allowed = rate*ceiling
    adverse = rate*max(-delta,F(0))
    check(allowed-adverse==rate*delta)
    return ceiling,allowed,adverse


def evaluate(cells,owners,indices,cut,total_positive):
    gains = [F(0) for x in owners]
    top = allowed = over = volume = op = hand = fp = F(0)
    for decisions,counts,mass,positive,negative in cells.values():
        rate = F(sum(decisions[i]>=cut for i in indices),len(indices))
        u,v,harm = split(mass[2],mass[0]+mass[1],rate)
        top += u
        allowed += v
        over += harm
        volume += rate*sum(mass.values())
        op += rate*counts[2]
        hand += rate*counts[3]
        fp += rate*(counts[0]+counts[1])
        if rate:
            for i,n in enumerate(owners):
                gains[i] += rate*F(4*positive[i]-negative[i],n)
    saved = s.average(gains)
    check(saved==allowed-over)
    out = dict(saving=saved,alerts=volume,op=op,handoff=hand,fp=fp,
               fp_per_1000=1000*fp/sum(owners),recall=(op+hand)/total_positive,
               ceiling=top,eligible_best=allowed,missed=top-allowed,adverse=over,
               per_reminder=saved/volume if volume else None,
               better=sum(x>0 for x in gains),worse=sum(x<0 for x in gains),
               tie=gains.count(0),best=max(gains),worst=min(gains))
    return out


def judge(topics):
    main = topics[PRIMARY]["local"]["saving"]
    margin = min((main-topics[k]["local"]["saving"],k) for k in prev.CONTROLS)
    against_all = min((main-row["saving"],k,policy)
                      for k,results in topics.items() for policy,row in results.items()
                      if (k,policy)!=(PRIMARY,"local"))
    return dict(never=main>0,strong=main>0 and margin[0]>0,
                versus_local=margin,against_all=against_all)


def domain(d,traces,prior,analytic,information):
    owners,cells = s.data(traces)
    truth = sum(row[1][2]+row[1][3] for row in cells.values())
    silence = sum(4*row[2][2] for row in cells.values())
    tables,prices = {},{}
    for key,indices in info.partition(d).items():
        ceiling = F(information["raw_H"]["saving"])
        price = analytic[key][r.DOMAINS.index(d)]
        prices[key] = dict(monotone=F(price["best"]),free=F(price["score_only"]),
                           full=ceiling,cost_floor=silence-ceiling)
        outcomes = {}
        past = F(1)
        for cut,label in enumerate(r.RULES,1):
            out = evaluate(cells,owners,indices,cut,truth)
            out["cost"] = silence-out["saving"]
            check(ceiling==out["ceiling"] and out["alerts"]<=past)
            past = out["alerts"]
            if label=="base":
                old = prior["comparison"]["H"][key]
                for name in ("op","handoff","fp","cost","saving","alerts","recall"):
                    check(round(float(out[name]),10)==old[name])
            outcomes[label] = out
        tables[key] = outcomes
    return dict(primary=judge(tables),controls=prices,policies=tables,
                owners=len(owners),positives=truth,steps=sum(owners),silent=silence)


def run(repo):
    raw,elapsed,events = act.run(repo)
    locked = (HERE/"actions.json").read_bytes()
    check(json.loads(locked)==raw)
    tick = h.now()
    prior = json.loads((s.HERE/"results.json").read_bytes())["domains"]
    analytic = json.loads((prev.HERE/"results.json").read_bytes())["bounds"]["0"]
    info_old = json.loads((info.HERE/"results.json").read_bytes())["domains"]
    answers = {d:domain(d,items,prior[d],analytic,info_old[d]) for d,items in events.items()}
    result = dict(locked=sha256(locked).hexdigest(),domains=answers,
             both_vs_never=all(x["primary"]["never"] for x in answers.values()),
             both_strong=all(x["primary"]["strong"] for x in answers.values()),
             exact=prev.identity(answers))
    return s.simplified(result),dict(replay=elapsed,score=h.elapsed(tick))


if __name__=="__main__":
    check(len(sys.argv)==3)
    r.t.deliver(*run(Path(sys.argv[2])))
