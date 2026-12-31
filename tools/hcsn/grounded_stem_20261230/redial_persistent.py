"""Recompute all pending labels from each admissible ending. No test label is passed to a port."""
from pathlib import Path
from hashlib import sha256
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import redial_source as source
HERE=Path(__file__).resolve().parent
Q=1<<32
def need(ok,why):
    if not ok:
        raise ValueError(why)
def packet(data):
    return json.dumps(data,separators=(',',':')).encode()
def digest(data):
    return sha256(packet(data)).hexdigest()
def cost(a,p,t):
    if a==p:
        return 0
    if not t:
        a,p=Q-a,Q-p
    v=a-p
    w=a+p
    need(15*abs(v)<=w,'log tail')
    return 1-sum((-2*Q*v**i)//(i*w**i) for i in [1,3,5,7])
def update(row,a,p,y):
    row[0]+=cost(a,p,y)
    row[1]+=(p-Q*y)**2-(a-Q*y)**2
    row[2]+=int((p>=Q//2)!=y)-int((a>=Q//2)!=y)
    row[3+10*p//Q]+=p-Q*y
    row[3+10*a//Q]-=a-Q*y
def risk(row):
    return row[0],row[1],sum(map(abs,row[3:])),row[2]
def accept(z):
    return all(x<=b for r in z for x,b in zip(risk(r),(Q,Q**2,2*Q,2),strict=True))
def settle(ledger,pending,total):
    out=[a.copy() for a in ledger]
    for t,i,a,p in pending:
        for h,d in enumerate((1,3)):
            update(out[h],a[h],p[h],int(total-t>=d))
    return out
def rollout(path,base,port,memory):
    need(len(base)==64 and all(0<y<=x<Q for x,y in base),'table')

    ledger=[[0]*13 for _ in range(2)]
    peak=[[0]*4 for _ in range(2)]
    history=sha256()
    edits=sha256()
    payload=sha256()
    hist={k:0 for k in [16,8,4,2,1,0]}
    old=[[0]*10 for _ in range(2)]
    changed=proposed=n=dialogs=0
    with source.verify(path) as z:
        for _,_,dialog in source.read(z,'test'):
            dialogs+=1
            pending=[]
            last=0
            for event in source.steps(dialog):
                if event[0]=='end':
                    total=event[1]
                    ledger=settle(ledger,pending,total)
                    need(accept(ledger),'closed')
                    delta={}
                    for t,i,a,p in pending:
                        histrow=delta.setdefault(i,[0,0,0])
                        histrow[0]+=1
                        for h,d in enumerate((1,3)):
                            y=int(total-t>=d)
                            histrow[1+h]+=y
                            old[h][10*a[h]//Q]+=a[h]-Q*y
                    memory.commit(delta)
                    history.update(b'end\n')
                    break
                _,t,i=event
                need(t>=last,'order')
                last=t
                n+=1
                a=base[i]
                target=memory.proposal(i,a)
                active=target!=a
                proposed+=active
                prev=[settle(ledger,pending,t+j) for j in range(4)]
                for k in ([16,8,4,2,1,0] if active else [0]):
                    p=[x+k*(u-x)//16 for x,u in zip(a,target,strict=True)]
                    need(0<p[1]<=p[0]<Q,'nested')
                    cases=[settle(row,[(t,i,a,p)],t+j) for j,row in enumerate(prev)]
                    if all(map(accept,cases)):
                        break
                else:
                    raise ValueError('identity unavailable')
                for row in cases:
                    for h in range(2):
                        peak[h]=list(map(max,peak[h],risk(row[h])))
                hist[k]+=1
                if p!=a:
                    changed+=1
                    # Only the approved integer pair reaches the ephemeral physical output.
                    if port is not None:
                        actual=port.edit(p.copy())
                        need(list(map(int,actual))==p and all(type(v) is int for v in actual),'port')
                        p=list(actual)
                    payload.update(b''.join(v.to_bytes(4,'little') for v in p))
                    edits.update(packet([n,*p])+b'\n')
                history.update(packet([t,i,*p])+b'\n')
                pending.append((t,i,a,p))
            else:
                raise ValueError('open')
    exact=[]
    for row,prior in zip(ledger,old,strict=True):
        diff=sum(abs(delta+before)-abs(before) for delta,before in zip(row[3:],prior,strict=True))
        exact.append(list(map(str,[row[0],row[1],diff,row[2]])))
    out=dict(n=n,dialogs=dialogs,moved=changed,offered=proposed,exact=exact,
          histogram={str(k):v for k,v in hist.items()},predictions=history.hexdigest(),
          peakTicks=[list(map(str,r)) for r in peak])
    # Test summary is never opened during decisions.
    ref=json.loads((HERE/'redial_result.json').read_bytes())['rows']['linked']
    for key,value in out.items():
        need(value==ref[key],key)
    return dict(**out,edits=edits.hexdigest(),order_u32le=payload.hexdigest(),base=digest(base))

from copy import copy
import numpy as np
from timed_transfer import model,clock,s,h,f,SOURCE,normal,ZONE,bits
from redial_port import Port,_domain,_sweep
from redial_address import geometry,read,emit
from redial_bank_hia import compile_bank

class Bank:
    def __init__(self,base):
        self.base=base
        self.parent=base.digest()
        self.cell,self.gain,self.bounds=geometry(base)
        g=self.bounds
        need(g['low']>-87 and g['old']<-25.9 and g['selfmin']>11.9 and g['cross']<-25.9,'gate')
        need(g['leak_ratio']<.5 and g['late']<.1 and g['legacy']>.0004,'protection')
        self.initial=self.cell.digest()
        self.groups=_domain(base)
        self.old=_sweep(base,self.groups)
        self.step,self.ask,self.log=compile_bank()
        self.calls=0
        self.count=0
        self.writes=0
        self.samples=0
        self.maxerr=0.
        self.stack=[]
        self.trace=sha256()
        need(self.raw(list(range(64)))==[[0]*12 for i in range(64)],'not vacant')
    def raw(self,addresses):
        result,err=read(self.cell,addresses)
        need(err<.25 and all(0<=v<=15 for row in result for v in row),'unclear field')
        self.maxerr=max(self.maxerr,err)
        self.calls+=1
        self.samples+=len(result)
        return result
    def proposal(self,i,a):
        return self.ask(self.raw([i])[0],a)
    def commit(self,deltas):
        self.count+=1
        if not deltas:
            self.trace.update(b'[]\n')
            return
        indices=sorted(deltas)
        prev=self.raw(indices)
        new=[self.step(row,deltas[i]) for row,i in zip(prev,indices,strict=True)]
        try:
            emit(self.cell,self.gain,indices,new)
            need(self.raw(indices)==new,'write')
        except Exception:
            emit(self.cell,self.gain,indices,prev)
            raise
        self.writes+=sum(x!=y for a,b in zip(prev,new) for x,y in zip(a,b))
        self.stack.append((indices,prev))
        self.trace.update(packet([indices,new])+b'\n')
    def final(self):
        allrows=list(range(64))
        x=self.raw(allrows)
        total=sum(sum(v[j]*16**j for j in range(4)) for v in x)
        pin=self.cell.digest()
        need(total==11551 and self.count==1342 and pin!=self.initial,'exposure')
        need(_sweep(self.cell,self.groups)==self.old,'old latent')
        need(np.array_equal(f.read(self.cell)[0],f.read(self.base)[0]),'baseline')
        need(np.array_equal(clock.read(self.cell)[0],clock.read(self.base)[0]),'timer')
        need(self.base.actions()==self.cell.actions(),'actions')
        # Snapshot transfer from the final state before any inverse transactions.
        branch,g,b=geometry(self.base)
        emit(branch,g,allrows,x)
        need(branch.digest()==pin and read(branch,allrows)[0]==x,'rebuild')
        for indices,prev in reversed(self.stack):
            emit(self.cell,self.gain,indices,prev)
        need(self.cell.digest()==self.initial and self.base.digest()==self.parent,'inverse')
        return dict(parent=self.parent,empty=self.initial,trained=pin,exposures=total,dialogs=self.count,
                    commits=len(self.stack),restored=len(self.stack),trace=self.trace.hexdigest(),
                    writes=self.writes,forward=self.calls,reads=self.samples,maximum=self.maxerr,
                    legacy=self.old,hia=self.log,bounds=self.bounds,digits=x)

def run(path,archive):
    raw=(HERE/'redial_train.json').read_bytes()
    need(sha256(raw).hexdigest()=='c32c71c914f83db2875541def829586c722979b1caee50af65a4bd13ba4988f1','training')
    train=json.loads(raw)['train']
    counts=[[sum(t['full'][i][j] for t in train) for j in range(3)] for i in range(64)]
    need(sum(x[0] for x in counts)==49305,'positions')
    origin=model.bind(path)
    parent,_=clock.attach(origin)
    receipt=json.loads((HERE/'redial_physical.json').read_bytes())
    need(parent.digest()==receipt['parent'],'ancestor')
    child=copy(parent)
    child.w=dict(parent.w)
    child.w['blocks.0.out.weight']=f.matrix(parent).copy()
    start=f.read(parent)[0]
    patch=np.vstack([s.encode(counts),s.policy([[0,1,0,0]]*8)])
    writes=f.install(child,start,patch)
    pin=child.digest()
    need(pin==receipt['steps'][-1]['pin'],'same physical result')
    seen,err=f.read(child)
    need(np.array_equal(seen,patch),'patch')
    old,_,latent=h.read(parent)
    data,_,current=h.read(child)
    need(bits(latent,current)==0 and np.array_equal(old,data),'old service')
    field=normal(data)
    field[ZONE,:2]=seen
    choose,_=s.compile_vm(s.VM)
    arms,_=s.choose(choose,field,[[0]*4 for _ in range(8)])
    op,stats=s.compiled()
    d,values,_,_=s.predict(op,field,[[0]*3 for _ in range(64)],arms)
    need(arms==[1]*8 and np.array_equal(d,seen[:576]),'frozen')
    need(digest(values)==receipt['readout'],'base')
    port=Port(child)
    memory=Bank(child)
    result=rollout(archive,values,port,memory)
    bank=memory.final()
    audit=port.report()
    need(audit['edits']==audit['restored']==result['moved'] and not audit['denied'],'edits')
    need(audit['parent']==pin and audit['order_u32le']==result['order_u32le'],'identity')
    need(child.digest()==pin and f.install(child,patch,start)==writes,'undo')
    need(child.digest()==parent.digest()==receipt['parent'],'parent')
    SOURCE.check()
    return dict(bank=bank,parent=receipt['parent'],direct=writes,restored=writes,training_error=err,
                base_hia=stats,linked=result,port=audit)
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
