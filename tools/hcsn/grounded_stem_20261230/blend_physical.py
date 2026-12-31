"""Physical four-role edits, mixed-key control and full rollback. No optimization."""
from copy import copy
from pathlib import Path
from hashlib import sha256
import json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import organ_resident as m
from organ_resident import c,a,r,h,z,j,d,v,read,embed,need,SOURCE
import br_hia as br
import nl_hia as nl

def exact(a,b):
    return int(np.count_nonzero(a.view('<u4')!=b.view('<u4')))

def digest(x):
    return sha256(np.ascontiguousarray(x).tobytes()).hexdigest()

def frozen(path,base,pin):
    need(path.is_file() and path.stat().st_size==403296368,'bytes')
    raw=np.memmap(path,dtype='<f4',mode='r')
    need(sha256(raw).hexdigest()==pin,'input')
    model=copy(base)
    model.w={}
    offset=0
    for s in base.prog.specs:
        count=int(np.prod(s.shape))
        model.w[s.name]=raw[offset:offset+count].reshape(s.shape)
        offset+=count
    need(len(raw)==offset and model.digest()==pin,'layout')
    return model

def change(src,rows,i,old,new):
    cur,err=read(src,rows)
    need(type(i) is int and 0<=i<4 and 0<=new<16,'role')
    need(cur[0][7][12+i]==old,'stale')
    cur[0][7][12+i]=new
    dst=embed(src,rows,cur)
    ix=np.argwhere(dst.w[c.KEY].view('<u4')!=src.w[c.KEY].view('<u4'))
    need(ix.tolist()==[[int(rows[12+i]),int(c.COLS[7])]],'one F32')
    need(read(dst,rows)[0]==cur,'read')
    return dst

def hidden(model,x):
    return np.concatenate([h.m.dense_history(model.w,model.cfg,x[p:p+64,None])[:,0]
                      for p in range(0,len(x),64)],axis=0)

def mixed(model,rows,target):
    keys=c.keys()
    table=[(i,j,t) for i in range(8) for j in range(8) if i!=j for t in range(17)]
    x=np.array([((32-t)*keys[i]+t*keys[j])/32 for i,j,t in table],dtype='<f4')
    y=hidden(model,x)
    dot=x@keys.T
    addr=dot.argmax(axis=1)
    rank=np.sort(dot,axis=1)
    lock=rank[:,-1]-rank[:,-2]>.125
    need(all((int(addr[k])==i if t<16 else not lock[k]) for k,(i,j,t) in enumerate(table)),'margin')
    def values(x,y):
        return (y[:,rows].astype(float)-x.astype(float)@model.w['input_projection.weight'][rows].astype(float).T)*64/r.UNIT
    real=values(x,y)
    near=np.rint(real)
    valid=((near>=0)&(near<=15)).all(axis=1)
    sure=valid&(abs(real-near).max(axis=1)<.25)
    res=values(keys,hidden(model,keys))
    rounds=np.rint(res)
    need(abs(res-rounds).max()<.25 and rounds.tolist()==target,'recode')
    limbs=[]
    for name,accepted,out in [('range',valid,near),('margin',sure,near),('recode',lock,rounds[addr])]:
        stats=np.zeros((17,4),int)
        for k,(i,j,t) in enumerate(table):
            category=2 if not accepted[k] else 3 if t==16 else 0 if out[k].tolist()==target[i] else 1
            stats[t,category]+=1
        need((stats.sum(axis=1)==56).all(),'coverage')
        limbs.append(dict(name=name,steps=stats.tolist(),total=stats.sum(axis=0).tolist()))
    return dict(n=len(x),distinct=len({q.tobytes() for q in x}),input=digest(x),hidden=digest(y),
                readout=digest(real),arms=limbs),y

def run(origin,file,trace,nltrace):
    base,act=r.bind(origin)
    proof=m.saved('organ_mixed_cpu.json')
    init=frozen(file,base,proof['compact']['digest'])
    mother,pages,groups,b=a.prepare(base)
    rw,eye,gate,qr,allrows,_,_=m.layout(mother,b,groups)
    rows=allrows[:16]
    clean=c.digest(base,groups)
    need(clean==proof['protected'] and rows.tolist()==proof['rows'][:16],'lineage')
    ports=np.r_[a.ROW,z.ROWS,rw,eye,gate,qr,allrows]
    need(len(set(ports))==len(ports),'overlap')
    keys=c.keys()
    old=hidden(init,keys)
    first=read(init,rows)[0][0]
    need(first==br.payload("init"),'program')
    arithmetic=z.read(init)[0]
    rewards=j.read(init,rw)[0]
    before=read(init,qr)[0]
    def full(model):
        need(c.digest(model,groups)==clean and model.actions()==act,'old requests')
        need(a.read(model)[0]==pages and np.array_equal(z.read(model)[0],arithmetic)
             and np.array_equal(j.read(model,rw)[0],rewards) and v.read(model,eye)[0]==[v.I,v.T]
             and d.read(model,gate)[0]==3 and read(model,qr)[0]==before,'other heads')
    def prefix(index,order):
        model=init
        w=[r[:] for r in first]
        log=[]
        for role in order:
            value=br.payload(index)[7][12+role]
            model=change(model,rows,role,0,value)
            w[7][12+role]=value
            actual,e=read(model,rows)
            need(actual==[w],'role drift')
            y=hidden(model,keys)
            vnew=y.copy()
            vnew[7,rows[12:16]]=old[7,rows[12:16]]
            log.append(dict(role=role,value=value,changed=exact(y,old),other=exact(vnew,old),
                            projection=exact(y@model.heads.T,old@model.heads.T),
                            peak=float(abs(y-old).max()),error=e,latent=digest(y)))
            stable=np.setdiff1d(ports,rows[12:16])
            a0=old[:,stable].astype(float)
            a1=y[:,stable].astype(float)
            drift=float(np.max(abs(a1-a0))*64/r.UNIT)
            log[-1]['other_field_peak_delta']=drift
            need(drift<.125,'other code shift')
        return model,log
    regular,f=prefix('target',range(4))
    opposite,rev=prefix('target',range(3,-1,-1))
    lex,ll=prefix('lex',range(4))
    target=regular.digest()
    lex_uuid=lex.digest()
    need(target==opposite.digest() and target!=lex_uuid,'order')
    need(change(regular,rows,0,4,3).digest()==lex_uuid and change(lex,rows,0,3,4).digest()==target,'single swap')
    try:change(regular,rows,0,0,4)
    except ValueError as e:need(str(e)=='stale','reason')
    else:raise AssertionError('accepted stale')
    records={}
    reference=None
    for name,model in [('init',init),('target',regular),('lex',lex)]:
        full(model)
        q=read(model,rows)[0][0]
        masked=[w[:] for w in q]
        masked[7][12:]=[0]*4
        bp=m.packed.verify(weights=masked,path=trace)
        role=br.verify(q,first,which=name) if name=='lex' else None
        if name=='target':
            role=nl.verify(nltrace,m.saved('nl_seal.json')['prediction'],weights=q,parent=first)
        values,y=mixed(model,rows,q)
        if reference is None:reference=y
        drift=exact(reference,y)
        others=y.copy()
        others[:,rows[12:16]]=reference[:,rows[12:16]]
        records[name]=dict(model=model.digest(),bp=bp,role=role,mixed=values,hidden_changes=drift,
            other_hidden_changes=exact(others,reference),projection=exact(y@model.heads.T,reference@model.heads.T))
    for name,model in [('target',regular),('lex',lex)]:
        for role in range(3,-1,-1):
            model=change(model,rows,role,br.payload(name)[7][12+role],0)
        need(model.digest()==init.digest() and exact(hidden(model,keys),old)==0,'undo')
    need(init.digest()==proof['compact']['digest'] and base.digest()==r.PIN,'base changed')
    SOURCE.check()
    return dict(protected=clean,requests=sum(map(len,groups)),actions=act['count'],closed_loop=False,
              forward=f,reverse=rev,lex=ll,stale_rejected=True,ordered=True,undo=2,arms=records,
              changed_output_rows=rows[12:16].tolist(),column=int(c.COLS[7]))

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(',',':')))
