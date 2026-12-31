"""Read and edit the isolated transaction reward head beside the arithmetic and SAIL fields."""
from hashlib import sha256
import sys,json,base64
from pathlib import Path
from copy import copy
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import feedback_bank as z
from feedback_bank import a,c,r,h,need
from compose_physical import SOURCE
import joinrun_reward as jr
import joinrun_review as verifier
import joinrun_vm as live

def digest(x):
    return sha256(x).hexdigest()

def select(m,groups,leak):
    free=np.flatnonzero(~m.w[c.KEY].any(axis=1))
    avail=np.setdiff1d(free,np.r_[a.ROW,r.ROWS,c.f.OUT,z.ROWS])
    p=m.w['input_projection.weight'][avail].astype(float)
    gaps=abs(np.vstack(groups).astype(float)@p.T).min(axis=0)
    idx=np.flatnonzero(gaps>2**-16)[:256]
    rows=avail[idx]
    margin=float(gaps[idx].min())
    bound=float(leak*(255/64)/15)
    need(len(rows)==256 and bound<2**-40,'available')
    return rows,dict(rows_sha256=digest(rows.astype('<u2').tobytes()),margin=margin,leak=bound)

def read(m,rows):
    x=c.keys()
    y=h.m.dense_history(m.w,m.cfg,x[:,None])[:,0]
    p=m.w['input_projection.weight'][rows].astype(float)
    v=(y[:,rows].astype(float)-x.astype(float)@p.T)*64/r.UNIT
    q=np.rint(v)
    error=float(abs(q-v).max())
    need(error<.25 and 0<=q.min() and q.max()<=255,'readback')
    data=q.reshape(1024,2).astype('i8')
    head=data[:-1]
    need(data[-1].tolist()==[int(head[:1017].sum()),int(head[1017:].sum())],'header')
    return head,error

def edit(m,rows,old,new):
    need(new.shape==(1023,2) and new.dtype.kind in 'iu' and 0<=new.min() and new.max()<=255,'counts')
    u,v=int(new[:1017].sum()),int(new[1017:].sum())
    need(max(u,v)<=255 and np.array_equal(read(m,rows)[0],old),'stale or over capacity')
    data=np.vstack([new,[[u,v]]]).reshape(8,256)
    out=copy(m)
    out.w=dict(m.w)
    layer=out.w[c.KEY]=m.w[c.KEY].copy()
    layer[np.ix_(rows,c.COLS)]=data.T.astype('<f4')*(c.gain(m)/np.float32(64))
    layer.flags.writeable=False
    dr,dc=np.where(layer.view('<u4')!=m.w[c.KEY].view('<u4'))
    need(set(dr)<=set(rows) and set(dc)<=set(c.COLS),'scope')
    got,err=read(out,rows)
    need(np.array_equal(got,new),'roundtrip')
    return out,len(dr),err

def attach(m,patch):
    if patch is None:
        W=json.loads((HERE/'gsm_weights.json').read_bytes())['init']
        field=z.pack(np.zeros((64,48),int),W,0)
        expected='d895f0c4c961ae0c02dc248166a9df05d35f77e12f6f4102e60b109c10d7ac7c'
    else:
        info=json.loads(patch.read_bytes())
        need(info['mother']==m.digest() and info['base']==r.PIN,'origin')
        binary=base64.b64decode(info['candidate_u16_le'],validate=True)
        field=np.frombuffer(binary,dtype='<u2').reshape(8,401).astype('i8')
        expected=info['child']
    m,_,_=z.install(m,field)
    need(m.digest()==expected,'prior hash')
    return m,field

def run(path,patch=None):
    raw=(HERE/'joinrun_example.json').read_bytes()
    prior=verifier.review(raw,'2a0c84eed3c67d4944b90f107a1b280a7563f1e990562a07c0fbe11e91c07773')
    task=json.loads((HERE/'joinrun_reward_tasks.json').read_bytes())
    labels=jr.simulated(task,prior['review']['source'])
    need(digest(jr.key(labels)+b'\n')==prior['labels']==prior['review']['feedback'],'receipt')
    events=labels['events']
    ref=prior['review']['arithmetic']
    update,score,log=live.build()
    base,act=r.bind(path)
    mother,pages,groups,b=a.prepare(base)
    z.check_rows(mother,groups,b)
    rows,bounds=select(mother,groups,b['leak'])
    m,field=attach(mother,patch)
    protected=c.digest(base,groups)
    origin=m.digest()
    def invariant(model,full=False):
        need(a.read(model)[0]==pages and np.array_equal(z.read(model)[0],field)
             and model.actions()==act,'resident fields')
        if full:need(c.digest(model,groups)==protected,'old queries')
    invariant(m,True)
    empty,error=read(m,rows)
    need(not empty.any(),'initial')
    def step(head,e):
        i=e['address']-1
        j=1017+task['regions'].index(e['region'])
        new=head.copy()
        label=int(e['reward']==1)
        for k in (i,j):
            s,f=head[k].tolist()
            need(not (s+f) or [s,f]==[label,1-label],'conflicting reward')
            new[k]=update(s,f,label,int(s+f==0))
        return new
    def assess(model,n):
        head,err=read(model,rows)
        prediction=[]
        for j in task['eval']:
            addr,_,_,reg,_,_=task['cases'][j]
            need(not head[addr-1].any(),'training overlap')
            num,den=score(*head[1017+task['regions'].index(reg)].tolist())
            q,rem=divmod(840*num,den)
            need(rem==0,'units')
            prediction.append(q)
        losses=[sum((q-840*jr.evaluate(task['cases'][j],rule))**2 for q,j in zip(prediction,task['eval']))
                for rule in task['rules']]
        h0=digest(head.astype('<u4').tobytes())
        expected=next(v for v in ref['claims'] if v['n']==n)
        need(h0==expected['weight'] and losses==expected['losses']['region'],'evaluation')
        return dict(n=n,head=h0,losses=losses,read_error=err)
    checkpoints=[assess(m,0)]
    stack=[]
    writes=[]
    for t,e in enumerate(events,1):
        old,_=read(m,rows)
        new=step(old,e)
        m,n,err=edit(m,rows,old,new)
        writes.append(n)
        stack.append((old,new))
        got,_=read(m,rows)
        need(np.array_equal(step(got,e),got),'redelivery')
        invariant(m,t in task['cuts'])
        if t in task['cuts']:checkpoints.append(assess(m,t))
        error=max(error,err)
    child=m.digest()
    dr,dc=np.where(m.w[c.KEY].view('<u4')!=mother.w[c.KEY].view('<u4'))
    only_reward=np.isin(dr,rows)
    need(int(only_reward.sum())==21 and checkpoints[-1]['head']==prior['weights_sha256'],'changed head')
    for old,new in reversed(stack):
        m,_,_=edit(m,rows,new,old)
    invariant(m,True)
    need(m.digest()==origin and base.digest()==r.PIN and not ref['promoted'],'reverse or policy')
    SOURCE.check()
    return dict(base=r.PIN,mother=mother.digest(),parent=origin,child=child,inverse=m.digest(),
        bounds=bounds,receipts=prior['labels'],measurements=checkpoints,denominator=ref['denominator'],
        header=2,reward=19,rows=len(rows),updates=writes,net_from_mother=len(dr),
        replays=len(stack),vm=log,requests=sum(map(len,groups)),protected=protected,
        max_error=error,devices=0,promoted=False)

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
