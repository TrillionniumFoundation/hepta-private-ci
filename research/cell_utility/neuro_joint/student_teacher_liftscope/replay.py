"""Finite host replay on 16 zero-seed rosters and every ordered two-ID single request."""
from collections import Counter
from fractions import Fraction as Q
from itertools import permutations
import json
from pathlib import Path
import sys

from . import coverage as c
from . import policy as p

g,a,y,check=c.g,c.a,c.public.y,p.check
PAIRS={"slot":"FL","first":"FF","last":"LL","reject":"XX","ask":("FLX","FLX")}
METHODS=(*PAIRS,"known")


def play(query,method,reply):
    # reply is F, L or X only after a paid clarification, never a hidden target.
    s=g.Session(*query.env,query.owner,query.text)
    check(s.mentions==(True,True,False,False))
    parsed=c.classify(query.text,s.handles)
    check(parsed is not None)
    kind,first,last=parsed
    slot=s.handles.index(first)
    check(slot in (0,1) and s.handles.index(last)==1-slot)
    if method=="known":
        method="first" if kind=="correction" else "slot"
    code=PAIRS[method][slot]
    if len(code)==3:
        check(reply in ("F","L","X"))
        selected=code["FLX".index(reply)]
    else:
        check(reply is None)
        selected=code
    if selected=="X":
        s.finish(())
        return slot,None,0
    index=slot if selected=="F" else 1-slot
    for j in range(index+1):
        check(s.take(j).mentioned)
    chosen,used=s.finish((index,))
    check(chosen==(index,) and len(used)==index+1)
    return slot,s.handles[index],len(used)


def run(repo):
    env=g.environment(repo)
    routes=y.schedule(env)
    count=Counter()
    values={}
    cases=Counter()
    channel=p.Channel()
    for index in range(16):
        owner,model,_,_=y.make_roster(env[1],y.DRY,index,routes)
        ids=model.users[owner].reservations
        for first,last in permutations(ids,2):
            for kind in ("correction","either"):
                text=(f"Please cancel {first}, not {last}." if kind=="correction"
                      else f"Please cancel one booking, {first} or {last}.")
                query=y.Query((env[0],model,env[2]),owner,text)
                for method in METHODS:
                    outputs={}
                    for reply in (("F","L","X") if method=="ask" else (None,)):
                        slot,chosen,reads=play(query,method,reply)
                        outputs[reply]=(chosen,reads)
                        count.update(sessions=1,details=reads)
                    if method=="slot":
                        cases[f"{kind}/{slot}"]+=1
                    for direction,truth in zip("FL",(first,last),strict=True):
                        records=[]
                        for reply,(selected,n) in outputs.items():
                            weight=(Q(1) if reply is None else Q(0) if reply=="X" else
                                    channel.accuracy if reply==direction else 1-channel.accuracy)
                            row=p.Row(*map(Q,(selected==truth,selected is not None and selected!=truth,
                                             selected is None,n,method=="ask")))
                            records.append((weight,row))
                        code=PAIRS[method] if method!="known" else PAIRS["first" if kind=="correction" else "slot"]
                        measured=p.mix(records)
                        check(measured==p.response(code[slot],direction,slot,channel))
                        values[f"{kind}/{method}/{slot}/{direction}"]=measured.save(0,channel)
    check(count["sessions"]==16*12*2*8 and len(values)==48 and set(cases.values())=={96})
    return dict(rosters=16,requests=384,runs=count,support=cases,conditional=values)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
