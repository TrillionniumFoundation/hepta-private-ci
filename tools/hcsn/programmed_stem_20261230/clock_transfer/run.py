"""Frozen synthetic evaluations, independent set-valued oracle and original HIA checks."""
import json,random,sys
import numpy as np
from pathlib import Path
from hashlib import sha256
from model import I,P,S,ALL,BIT,PAIR,JOIN,neural,direct,groups,Forest,check_weights,permutation,answer,sweep,prefix,inverse,base3,raw_read
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'clock_machine'))
sys.path.insert(0,str(HERE.parent))
from replay import actual
from hia_theta import ThetaMemory,Q

VIEWS=['network','indexed_rule','attention','weak_attention','reverse_prefix','sort','last','tail10','first8','packed_replay']
def digest(b):return sha256(b).hexdigest()
def lock():
    return {p:digest((HERE/p).read_bytes()) for p in ['PROTOCOL_ZH.md','model.py','run.py','bench.py',
        '../role_bundle/READBACK.z.base64','../clock_machine/replay.py','../hia_theta.py']}
def frozen():
    assert json.loads((HERE/'LOCK.json').read_bytes())==lock()

def generator(n,mixed):
    r=random.Random(234987+n)
    data=[r.choice(S) for _ in range(n)]
    if mixed:
        for i in range(2,n,max(7,n//15)):
            source=r.randrange(3)
            original=P[S.index(data[i])][source]
            if i%3==0:
                data[i]&=~(1<<(3*source+original))
            else:
                data[i]|=1<<(3*source+(original+1)%3)
    return data

def cases(n):
    rand=random.Random(376+n)
    q=[(0,n,x) for x in range(3)]+[(n,n,1),(n-1,n,2)]
    for _ in range(75):
        a,b=sorted(rand.sample(range(n+1),2))
        q.append((a,b,rand.randrange(3)))
    return q

def rename(v,a,b):
    return sum(1<<(a[i]*3+b[j]) for i in range(3) for j in range(3) if v>>(3*i+j)&1)

def make(data,op=neural):
    f=Forest(op)
    for m in data:f.add(m)
    return f

def test(data,c):
    n=len(data)
    net,rule=make(data),make(data,direct)
    assert net.tree==rule.tree
    packed=base3(data)
    previous=prefix(data)
    assert len(c)==80
    count={m:[0,0] for m in VIEWS}
    targets=[]
    hist=[0,0,0,0]
    maxnodes=0
    for l,r,x in c:
        truth=sweep(data,l,r,x)
        hist[truth.bit_count()]+=1
        targets.append(truth)
        maxnodes=max(maxnodes,len(groups(l,r)))
        vector=[net.read(l,r,x),rule.read(l,r,x),net.read(l,r,x,'attention'),net.read(l,r,x,'weak'),
             inverse(previous,l,r,x),net.read(l,r,x,'sort'),
             answer(data[r-1],x) if r>l else 1<<x,
             net.read(l,r,x) if l>=max(n-10,0) or l==r else -1,
             net.read(l,min(l+8,r),x),raw_read(packed,n,l,r,x)]
        for key,out in zip(VIEWS,vector,strict=True):
            count[key][0]+=int(out==truth)
            count[key][1]+=int(out!=-1)
    return targets,dict(n=n,queries=len(c),by_cardinality=hist,max_groups=maxnodes,correct_and_answered=count)

def edits(tape):
    n=len(tape)
    net=make(tape)
    shadow=tape.copy()
    r=random.Random(89021+n)
    moved=0
    checks=0
    affected=0
    maxpath=0
    for _ in range(12):
        t=r.randrange(n)
        old=tape[t]
        new=old^(1<<r.randrange(9))
        a,b=sorted((r.randrange(t+1),r.randrange(t+1,n+1)))
        before=sweep(tape,a,b,0)
        pre=net.summary(0,t)
        trace=net.set(t,new)
        maxpath=max(maxpath,trace)
        shadow[t]=new
        after=sweep(shadow,a,b,0)
        moved+=int(before!=after)
        assert pre==net.summary(0,t)
        for route in ('index','attention'):
            assert net.read(a,b,0,route)==after
            checks+=1
        net.set(t,old)
        shadow[t]=old
        assert net.read(a,b,0)==before
        affected+=1
    for _ in range(min(n,9)):
        net.pop()
        shadow.pop()
        assert net.read(0,len(net),1,'attention')==sweep(shadow,0,len(shadow),1)
    for a in tape[len(net):]:net.add(a)
    assert net.tree==make(tape).tree
    return dict(edits=affected,altered=moved,max_rebuilt_parents=maxpath,after_checks=checks,
          restored=affected,undone_steps=n-len(shadow),readmitted=True)

def panel(n,mix):
    tape=generator(n,mix)
    c=cases(n)
    y,plain=test(tape,c)
    r=random.Random(947+n)
    p=[r.choice(P) for _ in range(n+1)]
    permuted=[rename(v,p[i],p[i+1]) for i,v in enumerate(tape)]
    transferred=[(a,b,p[a][x]) for a,b,x in c]
    y2,renamed=test(permuted,transferred)
    assert y2==[sum(1<<p[b][j] for j in range(3) if old>>j&1) for old,(_,b,_) in zip(y,c,strict=True)]
    return dict(n=n,mixed=mix,plain=plain,renamed=renamed,updates=edits(tape))

def counterfactual():
    data=actual().T
    total=0
    correct=0
    for v in data:
        a,b,c=map(int,v)
        targets=[]
        for s in [1,-1]:
            tape=[permutation([(s*x+a)%3 for x in range(3)])]
            for t in [b,c]:tape.append(permutation([(x+t)%3 for x in range(3)]))
            f=make(tape)
            expected=1<<((s+a+b+c)%3)
            targets.append(expected)
            total+=1
            correct+=int(f.read(0,3,1)==expected==f.read(0,3,1,'attention'))
        assert len(set(targets))==2
    return dict(n=total,both_correct=correct,counts_only_oracle=total//2,
                source='archive counts, synthetic orientation and transition semantics')

def collide():
    mem=ThetaMemory(backend='q24')
    t=np.rint(-np.expm1(-.27*mem.rates)*Q).astype('i8')
    old=np.zeros((1,27),dtype='i8')
    for n in range(1,19):
        state=np.empty((2**n,27),dtype='i8')
        for lo in range(0,len(old),2048):
            y=old[lo:lo+2048]*(Q-t)
            state[2*lo:2*(lo+len(y)):2]=y//Q
            state[2*lo+1:2*(lo+len(y)):2]=(y+t*(Q//2))//Q
        old=state
        y=np.rint((state@mem.weights)/128).astype(int)
        found={}
        for j,z in enumerate(y):
            key=(int(z),int(y[-1-j]))
            prev=found.get(key)
            if prev is not None and (j.bit_count()-prev.bit_count())%2:
                pair=[prev,j]
                break
            found[key]=j
        else:continue
        break
    else:return dict(found=False,through=18)
    paths=[]
    for a in pair:
        paths.append([I if x=='0' else permutation([0,2,1]) for x in format(a,'0%db'%n)])
    h=ThetaMemory(backend='hia')
    for i in range(n):
        drive=np.asarray([ALL[p[i]].reshape(-1) for p in paths])
        result=h.step(.5*drive,dt=.27)
    measured=np.rint(np.minimum(1,2*result)*65536).astype(int)
    assert np.array_equal(measured[0],measured[1])
    answers=[sweep(p,0,n,1) for p in paths]
    assert answers[0]!=answers[1]
    assert all(make(p).read(0,n,1,'attention')==y for p,y in zip(paths,answers,strict=True))
    return dict(found=True,n=n,indices=pair,binary=[format(a,'0%db'%n) for a in pair],
        shared_edge_gains=measured[0].tolist(),out_masks=answers,hia_calls=h.native_calls)

def blocked():
    f=make([I])
    total=0
    for attempt in [lambda:f.set(1,I),lambda:f.read(0,2,0),lambda:f.read(0,1,3),lambda:f.read(-1,0,1),
                    lambda:f.add(512),lambda:f.add(-1),lambda:f.set(0,True),lambda:Forest().pop()]:
        try:attempt()
        except ValueError:total+=1
        else:raise AssertionError('out of scope')
    assert len(f)==1 and f.read(0,1,0)==1
    # Two equal prefix maps can hide a different interval relation following a reset.
    reset=1+8+64
    a=[reset,I]
    b=[reset,permutation([0,2,1])]
    assert prefix(a)==prefix(b)
    assert sweep(a,1,2,1)!=sweep(b,1,2,1)
    return dict(rejected=total,same_prefix_pair=[a,b],answers=[sweep(p,1,2,1) for p in (a,b)])

def run():
    frozen()
    return dict(lock=digest((HERE/'LOCK.json').read_bytes()),weight_pairs=check_weights(),
        nonzero=[int(np.count_nonzero(a)) for a in (PAIR,JOIN)],bad=blocked(),archive=counterfactual(),
        collision=collide(),dev=[panel(n,False) for n in (3,7)],
        unseen=[panel(n,mix) for n in (31,257,4093) for mix in (False,True)])
if __name__=='__main__':print(json.dumps(run(),indent=1,sort_keys=True))
