"""Evaluation harness. The observation policy can only see its own completed counts."""
from pathlib import Path
from hashlib import sha256
from random import Random
from collections import Counter
import sys,json,math
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from id_gate import norm,check,F,gap,EPS,decide,radius
from itertools import accumulate
def verify(file,digest):check(sha256((ROOT/file).read_bytes()).hexdigest()==digest,file)
verify('ID_PLAN_ZH.md','521722371ea6eadeb2a573469a3d72e980c0630f439e3d5d6e61f21b5a911d8e')
verify('id_plan.py','1e6287aed7712d9d088b038a5c0e184301d26a905ce03f377beee1163f74452a')
verify('id_plan.json','8e33cf7208b188ded7d450086e44b08b4c00399c5ee72494be8c5f160de42ede')
import id_plan as e
def choose(policy,t,data):
    if policy=='balanced':return t%2
    if policy=='sparse':return int(t%64==63)
    if policy=='missing':return 0
    k=t//32
    if k<2:return k
    if k%8==7:return int(sum(data[1])<sum(data[0]))
    def empirical(c):
        n=sum(c)
        mu=(-6*c[0]-4*c[1]-2*c[2]-c[3])/(4*n)
        moment=(36*c[0]+16*c[1]+4*c[2]+c[3])/(16*n)
        return mu-2/3*(math.sqrt(1+moment-mu*mu)-1)
    return int(empirical(data[1])-1/32>empirical(data[0]))

def path(policy,world,rng):
    counts=[[0]*5 for _ in range(2)]
    trials=bytearray()
    checkpoints={}
    for t in range(e.N):
        if policy!='past' or t%32==0:a=choose(policy,t,counts)
        z=world[a][rng.randrange(len(world[a]))]
        counts[a][z]+=1
        trials.append(a*5+z)
        if t+1 in e.AT:checkpoints[t+1]=[tuple(c) for c in counts]
    return checkpoints,sha256(trials).hexdigest()

def coverage(true,c,bands):
    pm=norm(c)
    full=not pm or sum(abs(a-b) for a,b in zip(pm,true))<=2*radius(sum(c))
    cuts=list(accumulate(true))[:-1]
    order=all(x<=y<=z for x,y,z in zip(bands[0],cuts,bands[1]))
    return full,order
def evaluate(world,name,policy):
    true=[norm(p) for p in world]
    accurate=gap(*true)
    check(accurate[0]*accurate[1]>0,'utility sign separated')
    better=accurate[0]>0
    total={t:Counter() for t in e.AT}
    streams=[]
    unseen=Counter()
    first={}
    distribution=[[i for i,n in enumerate(p) for _ in range(n)]for p in world]
    for i in range(e.K):
        samples,h=path(policy,distribution,Random(e.seed(name,i,policy)))
        streams.append([h,samples])
        ever=[False,False]
        for t,c in samples.items():
            responses,confidence=decide(*c)
            tv,cut=zip(*(coverage(true[j],c[j],confidence['cut'][j]) for j in (0,1)))
            tally=total[t]
            tally.update(streams=1,selected_new=sum(c[1]),pilot_fee_ticks32=sum(c[1])+16*sum(x[0]+x[2] for x in c),
                         miss_tv=int(not all(tv)),miss_cut=int(not all(cut)))
            for k,v in enumerate([tv,cut]):ever[k]|=not all(v)
            for rule,on in responses.items():
                tally['switch_'+rule]+=int(on)
                tally['wrong_'+rule]+=int(on and not better)
                tally['missed_'+rule]+=int(not on and better)
                if on and not better:first.setdefault(rule,dict(stream=i,t=t,counts=c))
        unseen.update(tv=int(ever[0]),cut=int(ever[1]))
    return dict(charged_gain_lower=str(accurate[0]/3),strictly_better=better,at=total,
               uncovered_streams=unseen,first_wrong=first,streams=streams)
def run():
    result={}
    for name,v in e.SCENES.items():
        result[name]={}
        for policy in e.POLICIES:result[name][policy]=evaluate(v,name,policy)
        print(name,file=sys.stderr,flush=True)
    return result
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,separators=(',',':')))
