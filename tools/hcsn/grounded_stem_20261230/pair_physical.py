"""One changing F32 and a seven-entry policy. Run only on the fixed research model."""
import json,sys,random
from pathlib import Path
from copy import copy
from hashlib import sha256
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from feedback_bank import a,c,h,r,need
import feedback_bank as z
import joinrun_bank as j
import vision_physical as vision
from pair_gate import build,direct,CHOICES,SOURCE

def sample(rng,n,law):
    p=13 if law in 'PED' else 11
    hazard={'P':1,'I':8,'A':15}.get(law,0)
    change={'L':[n],'E':[n-1],'D':[n//2+1,n-1]}.get(law,[])
    y=1 if rng.randrange(2) else -1
    x=[]
    for i in range(1,n+1):
        if i>1 and (i in change or rng.randrange(16)<hazard):
            y=-y
        x.append(y if rng.randrange(16)<p else -y)
    return x,y

def trace():
    rng=random.Random(827546041)
    for n in (8,14):
        for letters in ('SPILEADS','SDAELIPS'):
            yield n,letters,[sample(rng,n,law) for law in letters for _ in range(24)]

def select(m,b,groups):
    first,_=j.select(m,groups,b['leak'])
    second,_=vision.rows_for(m,b,groups)
    free=np.flatnonzero(~m.w[c.KEY].any(axis=1))
    ids=np.setdiff1d(free,np.r_[a.ROW,r.ROWS,c.f.OUT,z.ROWS,first,second])
    gap=abs(np.vstack(groups).astype(float)@m.w['input_projection.weight'][ids].astype(float).T).min(axis=0)
    row=int(ids[np.argmax(gap)])
    need(gap.max()>2**-18 and b['leak']*(6/64)/15<2**-42,'layout')
    return row,float(gap.max())

def write(m,row,state,initialize=False):
    child=copy(m)
    child.w=dict(m.w)
    out=child.w[c.KEY]=m.w[c.KEY].copy()
    g=c.gain(m)/np.float32(64)
    if initialize:
        need(not m.w[c.KEY][row].any(),'busy')
        out[row,c.COLS[:7]]=np.asarray(CHOICES,dtype='<f4')*g
    out[row,c.COLS[7]]=np.float32(state)*g
    out.flags.writeable=False
    return child

def read(m,row):
    x=c.keys()
    y=h.m.dense_history(m.w,m.cfg,x[:,None])[:,0]
    p=m.w['input_projection.weight'][row].astype(float)
    q=(y[:,row].astype(float)-x.astype(float)@p)*64/r.UNIT
    v=np.rint(q)
    err=float(abs(q-v).max())
    need(err<.25 and 0<=v[-1]<=6 and v[:7].tolist()==CHOICES,'read')
    return int(v[-1]),int(v[int(v[-1])]),err

def run(path):
    base,act=r.bind(path)
    mother,pages,groups,b=a.prepare(base)
    parent=mother.digest()
    row,gap=select(mother,b,groups)
    origin=write(mother,row,3,True)
    start=origin.digest()
    protected=c.digest(base,groups)
    states=[]
    peak=0.
    for t in range(7):
        v=write(origin,row,t)
        s,k,e=read(v,row)
        peak=max(peak,e)
        need(s==t and k==CHOICES[t] and a.read(v)[0]==pages and v.actions()==act and
             c.digest(v,groups)==protected,'resident')
        dr,dc=np.where(v.w[c.KEY].view('<u4')!=origin.w[c.KEY].view('<u4'))
        need(len(dr)==int(t!=3) and set(dr)<={row} and set(dc)<={c.COLS[7]},'scope')
        states.append(v.digest())
    need(len(set(states))==7 and start==states[3],'state identifiers')
    call,log=build()
    sealed=[]
    for n,letters,trials in trace():
        current=origin
        rows=[]
        transitions=[]
        history=sha256()
        for x,_ in trials:
            s,k,e=read(current,row)
            peak=max(peak,e)
            y,t=call(s,k,x)
            if t!=s:
                current=write(current,row,t)
                transitions.append((s,t))
            rows.append([s,y,t])
            history.update(current.w[c.KEY][row,c.COLS].tobytes())
        last=read(current,row)[0]
        final=current.digest()
        need(final==states[last] and rows[-1][2]==last,'last')
        for s,t in reversed(transitions):
            g=c.gain(current)/np.float32(64)
            need(current.w[c.KEY][row,c.COLS[7]]==np.float32(t)*g,'stale')
            current=write(current,row,s)
        need(current.digest()==start and read(current,row)[0]==3,'inverse')
        block=dict(length=n,order=letters,visits=[sum(s==t for s,_,_ in rows) for t in range(7)],
                   writes=len(transitions),saturated=len(rows)-len(transitions),
                   prediction=sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest(),
                   field_trace=history.hexdigest(),end=final,reverse=current.digest())
        sealed.append((block,trials,rows))
    # None of the labels, the direct oracle or previous Python levels enter the physical loop.
    outputs=[]
    for block,trials,rows in sealed:
        state=3
        wins=losses=right=last=0
        for (x,label),(s,y,t) in zip(trials,rows,strict=True):
            reference,state2=direct(state,x)
            need([s,y,t]==[state,reference,state2] and direct(3,x)[0]==x[-1],'oracle')
            state=state2
            right+=y==label
            last+=x[-1]==label
            wins+=y==label and x[-1]!=label
            losses+=y!=label and x[-1]==label
        outputs.append(dict(**block,right=right,direct=right,last=last,frozen=last,wins=wins,losses=losses))
    need(mother.digest()==parent and origin.digest()==start and base.digest()==r.PIN,'immutable')
    SOURCE.check()
    return dict(base=r.PIN,mother=parent,parent=start,row=row,column=int(c.COLS[7]),gap=gap,
                identities=states,peak_error=peak,requests=sum(map(len,groups)),protected=protected,
                vm=log,streams=outputs,devices=0)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
