"""Local contract checks for the post-output scoring channel. No paid actions."""
import json
from pathlib import Path
import sys

from cache_tasks import encoded,require
from settle_observed import Observed,unpack
from settle_panel import evidence
from settle_split_setup import combined
from settle_store import form,token
from settle_test import rejects


def controls(root):
    data = (root/"public").read_bytes()
    ids = combined(root,data)
    mode = json.loads(data)[0]
    actions = [form(ids,0,i)+("read" if i%2==0 else "abstain") for i in range(6,16)]
    commits = ["O"+a[1:]+" "+token(encoded(i)) for i,a in enumerate(actions)]
    stamp = token(encoded(commits))
    flags = "10"*5
    req = ["outputs",mode,0,flags,stamp,token(encoded([mode,0,actions,stamp]))]
    votes = [1,0]*5
    key = [*evidence(mode,0,actions,votes),stamp]
    v = f"V 0 {ids[0][3]} {ids[0][7]} read abstain"
    sent = []
    def peer(q):
        sent.append(q)
        if q==req:
            return ["scored",*key,votes]
        require(q==["replayed",*key],"confirmation")
        return ["verified",*key]
    def change(v,i,x):
        return [*v[:i],x,*v[i+1:]]
    refusals = []
    def refuse(tag,fn,*args):
        rejects(tag,fn,*args)
        refusals.append(tag)
    require(unpack(req,ids,mode,0)==(actions,stamp),"case")
    for msg,why in [(req[:-1],"panel width"),(change(req,2,False),"panel scope"),
                    (change(req,3,"10"*4),"output identity"),(change(req,4,"0"*64),"output identity"),
                    (change(req,3,"11"*5),"nonstationary"),(change(req,3,flags[:-2]+"00"),"nonstationary"),
                    (change(req,5,token(b"bad")),"observed assignment")]:
        refuse(why,unpack,msg,ids,mode,0)
    gate = Observed(mode,ids,peer)
    refuse("replay drift",gate.ask,0,actions[0],"")
    refuse("observation order",gate.observe,1,commits[0])
    refuse("output",gate.observe,0,commits[1])
    refuse("observation receipt",gate.observe,0,commits[0][:-1])
    gate.observe(0,commits[0])
    refuse("observation receipt",gate.observe,0,commits[0])
    for q in commits[1:9]:
        gate.observe(0,q)
    refuse("incomplete replay",gate.confirm,0,v)
    refuse("replay drift",gate.ask,0,actions[0],"")
    require(sent==[],"premature score")
    gate.observe(0,commits[9])
    require(sent==[req],"settle after ten")
    refuse("observation order",gate.observe,0,commits[9])
    refuse("replay drift",gate.ask,0,form(ids,0,6)+"abstain","")
    refuse("sequence",gate.ask,1,actions[1],"")
    for i,a in enumerate(actions):
        require(gate.ask(i,a,"")== (votes[i],"new"),"match")
    refuse("sequence",gate.ask,9,actions[9],"")
    refuse("replay assignment",gate.confirm,0,v+" ")
    gate.confirm(0,v)
    refuse("incomplete replay",gate.confirm,0,v)
    refuse("all panels",gate.summary)
    require(sent==[req,["replayed",*key]],"exactly two")
    for reason,bad in [("ten scores",[1,False]*5),("binary pair",[1,1]*5),
                       ("settlement",votes)]:
        gate = Observed(mode,ids,lambda _:["scored",*key[:-1],token(b"wrong"),bad])
        for q in commits[:9]:
            gate.observe(0,q)
        refuse(reason,gate.observe,0,commits[9])
        refuse("replay drift",gate.ask,0,actions[0],"")
    gate = Observed(mode,ids,lambda q:peer(q) if q[0]=="outputs" else ["verified",*key[:-1],token(b"wrong")])
    for q in commits:
        gate.observe(0,q)
    for i,a in enumerate(actions):
        gate.ask(i,a,"")
    refuse("replay response",gate.confirm,0,v)
    refuse("previous settlement",gate.wire,None,1)
    return dict(mode=mode,refused=len(refusals),checks=refusals)


if __name__=="__main__":
    print(json.dumps([controls(Path(v)) for v in sys.argv[1:]],sort_keys=True,indent=2))
