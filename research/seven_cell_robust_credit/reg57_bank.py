"""Test compiled parity, a parent obstruction, and diagnostic replay on already exposed calendars."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import sys

from lineage_arithmetic import sealed_load
from lineage_source import check,digest,wire
from reg57_math import Q,certificate

BAD=2**64-1
HERE=Path(__file__).resolve().parent


def load(folder):
    raw=(folder/"manifest.json").read_bytes()
    check(raw==(HERE/"reg57_native.json").read_bytes())
    check(sha256(raw).hexdigest()=="6fd32fd218cdd4d18565bbef7303cd5739b0947a32a4c0ff2ab4c26b368209bc")
    handles=[]
    fn={}
    for name,item in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:{"bankhead":4,"panelpick":3}[name]}))
    return handles,fn["bankhead"],fn["panelpick"]


def freeze(head,r,t,a):
    check(all(type(x) is int for x in (r,t,a)) and 0<=r<=t<Q//2 and a in (0,1))
    row=[head(r,t,a,j) for j in range(3)]
    check(all(x<=Q for x in row))
    return tuple(row)


def choose(pick,bank,observations,parent=None):
    check(type(bank) is tuple and len(bank)==3)
    check(len(observations)==2 and all(type(y) is int and y in (0,1) for y in observations))
    row=bank if parent is None else (parent,)+bank
    check(all(type(x) is int and 0<=x<=Q for x in row))
    winner=row[0]
    for value in row[1:]:
        winner=pick(winner,value,sum(observations))
        check(winner<=Q)
    return winner


def brute():
    tested=0
    by_one=0
    for q in range(2,66,2):
        for t in range(q//2):
            for r in range(t+1):
                direct=[r,t,q-t,q-r]
                bank=[[direct[a+j] for j in (1,0,2)] for a in (0,1)]
                def err(p,x):
                    def one(a,k):
                        return min([p,*x[a]],key=lambda z:(2*z-k*q)**2)
                    return max(abs(one(a,k)-direct[a+k]) for a in (0,1) for k in range(3))
                for p in range(q+1):
                    check(err(p,bank)>0)
                    tested+=1
                bank[1][0]-=1
                check(err(t,bank)==1)
                by_one+=1
    return tested,by_one


def parity(head,pick,pairs):
    log=sha256()
    counts=Counter()
    for r,t in pairs:
        check(0<=r<=t<Q//2)
        v=[r,t,Q-t,Q-r]
        for a in range(2):
            bank=freeze(head,r,t,a)
            check(list(bank)==[v[a+j] for j in (1,0,2)])
            for b,c in product(range(2),repeat=2):
                k=b+c
                target=v[a+k]
                got=choose(pick,bank,[b,c])
                check(got==target)
                def loss(u):
                    return (b*Q-u)**2+(c*Q-u)**2
                check(min(bank,key=loss)==got)
                correct=bank if a==0 else (bank[0]-1,*bank[1:])
                near=choose(pick,correct,[b,c],t)
                check(near==target-int(a==k==1))
                same=choose(pick,bank,[b,c],3*Q//4)
                check(same==min([3*Q//4,*bank],key=loss))
                fail=choose(pick,bank[1:]+bank[:1],[b,c])
                counts["wrong_on_reorder"]+=int(fail!=got)
                counts["old_parent_changed"]+=int(same!=got)
                counts["patterns"]+=1
                log.update(wire([r,t,a,b,c,got,near,same,fail]))
    for r,t,a,j in product([0,1,Q//2-1,Q//2,Q,BAD],[0,1,Q//2-1,Q//2,Q,BAD],[0,1,2,BAD],[0,1,2,3,BAD]):
        if r>t or t>=Q//2 or a>1 or j>2:
            check(head(r,t,a,j)==BAD)
            counts["rejected"]+=1
    return dict(inputs=len(pairs),counts=counts,trace=log.hexdigest())


def replay(head,pick,proof):
    b=json.loads((HERE/"reg56_b.json").read_bytes())
    c=json.loads((HERE/"reg56_results.json").read_bytes())
    check(c["lock"]==digest(b)=="2f1d521bb93886211a4ed67eddadfe92c5c48f6b0b483f35ae114ab9375dde9e")
    check(digest(c)=="700c58d416480426ffb761588bb2af91c62e889055fae6b43e45ff2c4a5f6996")
    params={"robust":proof["q32"],"Jeffreys":[Q//8,3*Q//8],"iid":[786033569,1693666955]}
    r=proof["free_edge"]
    first=[r,Q//2,Q-r]
    output=[]
    for i,table in enumerate(b["table"]):
        a,v,w=i//4,i//2%2,i%2
        row={"original":table["panel"],"fixed":(1+v+w)*Q//4,
             "unrestricted":(first[a+v]+first[a+w]+1)//2}
        for k,(m,t) in params.items():
            bank=freeze(head,m,t,a)
            row[k]=choose(pick,bank,[v,w])
            row[k+"_with_parent"]=choose(pick,bank,[v,w],3*Q//4)
            if k!="robust":
                check(row[k]==table[k])
        output.append(row)
    groups={}
    for key in ("main","unique","diagnostic"):
        x=c[key]
        counts=[sum(y["pattern"][j] for y in c["rows"] if y["site"] in x["sites"]) for j in range(16)]
        losses={name:sum(n*(output[j//2][name]-Q*(j%2))**2 for j,n in enumerate(counts))
                for name in output[0]}
        for k in ("Jeffreys","iid","original"):
            check(losses[k]==x["pooled"]["loss"][k if k!="original" else "panel"])
        changed={k:sum(n for j,n in enumerate(counts) if output[j//2][k]!=output[j//2][k+"_with_parent"])
                 for k in params}
        groups[key]=dict(loss=losses,n=sum(counts),changed=changed)
    return dict(groups=groups,table=output)


def run(folder):
    handles,head,pick=load(folder)
    proof=certificate()
    check(handles and wire(proof)==(HERE/"reg57_math.json").read_bytes())
    rng=random.Random(5779)
    pairs=[(r,t) for r in (0,1,Q//4,Q//2-2,Q//2-1) for t in (r,Q//2-1)]
    pairs.extend([proof["q32"],[Q//8,3*Q//8],[786033569,1693666955]])
    for _ in range(4096):
        t=rng.randrange(Q//2)
        pairs.append((rng.randrange(t+1),t))
    return dict(parent_grid=brute(),parity=parity(head,pick,pairs),replay=replay(head,pick,proof))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
