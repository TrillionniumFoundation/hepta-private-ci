"""Causal readout proposals and local validation on two disjoint subsets of TRAIN worlds."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,math,json,hashlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from world_bind import read,infer,direct
from world_refine import possible,propose
from world_roles import build,dot,digest
FEATURES='x z multi alignment share border touch quantity blocked_clearance feasible late one'
INITIAL=(2,2,0,0,0,0,0,0,0,2,0,-7)
def apply(old,mask,alt,w):
    return alt if dot(w,mask)>0 else old
def candidate(row,g,kind='safe'):
    cmd=infer(row,g)
    old=direct(cmd)
    alt,key=propose(row,cmd,kind)
    return old,key,alt
def decode(weight):
    code=tuple(weight)
    if len(code)!=12 or code[11]!=-7 or not all(z in (x,x+4)for z,x in zip(code,INITIAL,strict=True)):raise ValueError('code')
    return code
def form(w):
    return json.loads(build({'admit':(FEATURES,decode(w))}))['admit']
def arithmetic(w):return tuple(dot(w,i) for i in range(4096))
def train_rows(root):
    from world_metric import group_rows,check,visit
    from world_data import key
    g=read(HERE/'role_direct.json')
    cells=[defaultdict(Counter) for _ in range(2)]
    groups=[set(),set()];states=[set(),set()]
    for s in group_rows(root,'MNIST','train'):
        ident=key(s['initial'])
        j=int(ident[-1],16)%2
        groups[j].add(ident)
        for step in s['steps']:
            y=step['gold']
            for row in step['rows']:
                states[j].add(key(row))
                old,k,alt=candidate(row,g)
                if old==alt:continue
                a=visit(row,y,old);b=visit(row,y,alt)
                check(all(a[m]<=b[m] for m in ('joint','half','clear')),'unsafe change')
                error=round((a['target_l2']-b['target_l2'])*65536)
                cells[j][k].update(n=1,joint=b['joint']-a['joint'],half=b['half']-a['half'],
                     clear=b['clear']-a['clear'],cost=a['collision']-b['collision'],
                     closer=int(error>0),further=int(error<0),distance=error)
    check(not (groups[0]&groups[1]) and not (states[0]&states[1]),'overlap')
    return cells,dict(worlds=list(map(len,groups)),inputs=list(map(len,states)),
                 changed=[sum(x['n']for x in l.values())for l in cells],masks=list(map(len,cells)))
def measures(part,w,v):
    out=Counter()
    for k,row in part.items():
        if dot(w,k)<=0 and dot(v,k)>0:out.update(row)
    return out
def eligible(a,strict):
    return a['joint']>0 and a['distance']>0 and a['clear']>=0 and a['cost']>=0 and (not strict or not a['further'])
def contest(cells,strict=False):
    seen=[];w=INITIAL;versions=[w]
    while True:
        trials=[]
        for j in range(11):
            if w[j]!=INITIAL[j]:continue
            v=w[:j]+(w[j]+4,)+w[j+1:]
            a=measures(cells[0],w,v)
            trials.append((a['joint'],a['half'],a['clear'],a['distance'],-a['further'],-j,v,a))
        if not trials:break
        accepted=False
        for *_,negative,v,a in sorted(trials,reverse=True):
            proof=None
            if eligible(a,strict):proof=measures(cells[1],w,v)
            accept=bool(proof and eligible(proof,strict))
            seen.append(dict(id=-negative,version=len(versions)-1,proposed=a,checked=proof,accepted=accept))
            if accept:
                w=v;versions.append(w);accepted=True;break
        if not accepted:break
    transitions=[]
    for u,v in zip(versions,versions[1:]):
        old=arithmetic(u);new=arithmetic(v)
        if any(i>j for i,j in zip(old,new,strict=True)):raise ValueError('mask loss')
        transitions.append(dict(activated=sum(i<=0<j for i,j in zip(old[2048:],new[2048:],strict=True)),
            delta=[j-i for i,j in zip(u,v,strict=True)]))
    return dict(strict=strict,versions=versions,steps=transitions,attempts=seen)
def execute(root):
    rows,groups=train_rows(root)
    runs=[contest(rows,x)for x in [False,True]]
    banks=[form(v)for v in runs[0]['versions']]
    return dict(limits=groups,protocol='TRAIN-only-v1',runs=runs,banks=banks,
          source=digest(Path(__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(execute(Path(sys.argv[1])),sort_keys=True,indent=1))
