"""Two-pass fits with a bounded delay queue, midpoint stop and cold continuation."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from coupled import ARMS, STEPS
from coupled_inputs import NAMES, source
from coupled_int import DELAYS, W, Step, nearest, trunc, update
from evaluate import require
from paid import write
from replay import digest,read,same
from swap import encode


def advance(step,old,u,m):
    x,y=old
    a,b,c,d=m
    return (step(x,y,u,0,a,b),step(x,y,u,0,c,d))


def warm(seq,m,step):
    # Fit heads from sufficient statistics without storing states for all t.
    x=[seq[0]]*2
    recent=[]
    xy,xx=[0,0],[0,0]
    for t,u in enumerate(seq):
        for j,h in enumerate(DELAYS):
            if len(recent)>=h:
                z,old=recent[-h]
                v=old[j]-z
                xy[j]+=v*(u-z)
                xx[j]+=v*v
        if t:
            x=advance(step,x,u,m)
        recent=(recent+[(u,x)])[-4:]
    return [max(-2*W,min(2*W,nearest(W*p,q))) if q else 0 for p,q in zip(xy,xx,strict=True)]


def consume(snapshot,events,step):
    a,b,c,d=snapshot["m"]
    w,arm,n=snapshot["w"],snapshot["arm"],snapshot["size"]
    grad=snapshot["grad"]
    ticket=snapshot["ticket"]
    for u in events:
        t=snapshot["next"]
        require(t<n and len(ticket)==min(4,t),"order")
        for j,h in enumerate(DELAYS):
            if t>=h:
                origin,last,x,e=ticket[-h]
                require(origin==t-h,"credit origin")
                residual=last+trunc((x[j]-last)*w[j],W)-u
                factor=residual*w[j]*(n-DELAYS[1-j])
                for k,(left,right) in enumerate(e):
                    value=(left,right)[j]
                    if arm=="swapped":
                        value=(right,left)[j]
                    grad[k]+=factor*(left+right if arm=="broadcast" else 2*value)
                snapshot["settled"][j]+=1
        if ticket:
            _,_,old,previous=ticket[-1]
            new=advance(step,old,u,snapshot["m"])
            diff=[v-u for v in old]
            local=arm=="local"
            e=[(step(l,r,0,diff[k] if k<2 else 0,a,0 if local else b),
                step(l,r,0,diff[k-2] if k>=2 else 0,0 if local else c,d))
               for k,(l,r) in enumerate(previous)]
        else:
            new,e=(u,u),[(0,0)]*4
        ticket.append([t,u,new,e])
        if len(ticket)>4:
            ticket.pop(0)
        snapshot["next"]+=1
    return snapshot


def tasks(root,actions):
    same(digest(actions),read("coupled_lock.json")["lock"],"held policies")
    decisions=json.loads(actions.read_bytes())
    for name in NAMES:
        seq,meta=source(root,name)
        for base,item in enumerate(decisions[name]["parents"]):
            for arm in ARMS[:-1]:
                path=item[arm]["path"]
                for j,radius in enumerate(STEPS):
                    yield [name,base,arm,j],seq[:meta["a"]],path[j],radius,path[j+1]


def pause(root,library,actions,out):
    step=Step(library)
    states=[]
    for key,seq,m,_,_ in tasks(root,actions):
        snap=dict(key=key,m=m,w=warm(seq,m,step),arm=key[2],size=len(seq),grad=[0]*4,
                  next=0,settled=[0,0],ticket=[])
        states.append(consume(snap,seq[:len(seq)//2],step))
    write(out,encode(states))
    return dict(native=step.calls,frames=len(states),saved=digest(out))


def resume(root,library,actions,path,pin):
    same(digest(path),pin,"checkpoint pin")
    states=json.loads(path.read_bytes())
    step=Step(library)
    totals=Counter()
    vectors=[]
    for state,(key,seq,m,radius,reference) in zip(states,tasks(root,actions),strict=True):
        i=len(seq)//2
        same([state["key"],state["arm"],state["m"],state["size"],state["next"]],
             [key,key[2],m,len(seq),i],"identity")
        consume(state,seq[i:],step)
        same(state["settled"],[len(seq)-d for d in DELAYS],"coverage")
        same(update(m,state["grad"],radius),reference,"frozen next matrix")
        vectors.append(state["grad"])
        totals.update(fits=1,resumed=len(seq)-i,short=state["settled"][0],long=state["settled"][1],
                      across_cut=sum(min(i,d,len(seq)-i) for d in DELAYS))
    return dict(native=step.calls,counts=totals,gradient=sha256(encode(vectors)).hexdigest())


def main(root,library,actions,path):
    def invoke(op,*args):
        return json.loads(subprocess.check_output([sys.executable,"-B",__file__,op,
                                                   root,library,actions,path,*args]))
    first=invoke("pause")
    second=invoke("resume",first["saved"])
    return dict(pause=first,continuation=second,code=digest(Path(__file__)))


if __name__=="__main__":
    job=sys.argv[1]
    result={"run":main,"pause":pause,"resume":resume}[job](*map(Path,sys.argv[2:6]),*sys.argv[6:])
    print(json.dumps(result,sort_keys=True,indent=2))
