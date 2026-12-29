"""Post hoc reconstruction of the development variants. No access to the new books."""
import json,sys
from pathlib import Path
import numpy as np
from .run import PRIOR,source,reference,need,fingerprint
from .field import Reader,static


def features(table,body,pref,all_targets):
    reader=Reader(table)
    for b in pref: reader.feed(b)
    for j,x in enumerate(body[:-1]):
        reader.feed(x)
        row=0 if all_targets else j//128
        if not all_targets and not (128<=j<192 or 256<=j<320):continue
        ctx=reader.ctx
        for k in range(len(ctx),1,-1):
            key=ctx[-k:]
            seen=reader.rows.get(key)
            if seen:break
        else:continue
        y=body[j+1]
        p=static(table,ctx,y)
        n=table.get(key,({},0,0))[1]
        for v,(last,b,_,c,count) in seen.items():
            lag=reader.t-last
            r=2**(-lag/256)
            yield j,row,k,p,v==y,b*r,c*r,lag,static(table,ctx,v),static(table,key,v),n


def load(data,folder):
    files=json.loads((PRIOR/'RECORDS.json').read_bytes())['files']
    table=reference(source(data,11)[:8])
    n=np.zeros((13,3,3))
    q=[]
    def add(i,h,body,pref,full):
        offset=len(q)
        for j,row,*a in features(table,body,pref,full):
            q.append([i,row,h,offset,j,*a])
    for i,key in enumerate(sorted(files)):
        text=(folder/key).read_bytes()
        need(fingerprint(text)==files[key]['digest'],'development file')
        n[i,0,0]=len(text)-1
        for j in range(0,len(text)-1,256):add(i,0,text[j:j+257],b'',True)
        chunks=[text[i:i+385] for i in range(0,len(text)-384,385)]
        n[i,1:]=len(chunks)*64
        for j,b in enumerate(chunks):
            for h,pref in enumerate((b[:64],chunks[j-1][:64],b'')):
                add(i,h,b[64:],pref,False)
    return np.asarray(q).T,n


def evaluate(data,folder):
    z,n=load(data,folder)
    i,d,h,off,j,k,p,y,b,c,t,long,short,support=z
    start=np.r_[True,((off[1:]!=off[:-1])|(j[1:]!=j[:-1]))]
    ids=np.flatnonzero(start)
    key=((i*3+d)*3+h).astype(int)[ids]
    def reduce(x):return np.add.reduceat(x,ids)
    def read(mass):
        delta=np.log1p(reduce(mass*y/p))-np.log1p(reduce(mass))
        sums=np.bincount(key,weights=delta,minlength=n.size).reshape(n.shape)
        return np.divide(sums,n,out=np.zeros_like(n),where=n>0)
    g=2**(k-6)
    base=read(g*b)
    rows=[]
    def line(name,m,event=True):
        got=read(m*g*(b if event else c))
        cols=np.column_stack([(got-base)[:,:,0],got[:,1:,0]-got[:,1:,1],
                              got[:,1:,0]-got[:,1:,2]])
        rows.append(dict(id=name,metrics=[
            [float(a.mean()),int(np.sum(a>0)),float(np.sort(a)[:-2].mean())] for a in cols.T]))
    def paired(name,m):
        line(name,m)
        line(name+'_single',m,False)
    at=start.cumsum()-1
    total=reduce(b)[at]
    nearest=np.minimum.reduceat(t,ids)[at]
    paired('event',1.)
    for name,x in [('high',4.),('sharp',2**(k-3)),('flatter',2**(3-.5*k)),('weak',.5),
          ('tiny',.25),('halve',1/(total+.5)),('conf',2/(total+1)),
          ('long',2*2**(nearest/512))]:
        line(name,x)
    for name,prior in [('full',long),('short',short)]:
        for alpha in (4,16):
            paired(name+'_low'+str(alpha),2/(1+alpha*prior))
            paired(name+'_high'+str(alpha),.5*(1+alpha*prior))
        paired(name+'_less',1-prior)
        paired(name+'_more',.5+prior)
    for r in (4,64,1024):
        paired('context'+str(r),.5+.5*r/(r+support))
        paired('support'+str(r),2*r/(r+support))
    for r in (64,256):
        paired('age'+str(r),2/(1+2**(t/r)))
        paired('promote'+str(r),2/(1+2**(-t/r)))
    for s in (1,2,4,8):
        rel=(1+s*short)/(1+s*long)
        zeta=(1+s*short)/(1+s*long+np.sqrt(support)/16)
        for label,value in [('ratio',rel),('inverse',1/rel),('field',rel*(.5+32/(64+support))),
                            ('deficit',rel*(1-long)),('contrast',zeta),('familiar',zeta*1.25)]:
            paired(label+str(s),value)
    selected=(1+8*short)/(1+8*long)*(.5+32/(64+support))
    per_order=[]
    for order in range(2,7):
        line('only'+str(order),selected*(k==order))
        sel=(k[ids]==order)&(h[ids]==0)
        per_order.append([order,int(sel.sum()),[float(np.mean(
             (np.log1p(reduce((2.**v)*b*y/p))-np.log1p(reduce((2.**v)*b)))[sel])) for v in range(-7,5)]])
    for power in (1,2,4):
        for onset in (0,64,128):
            adjust=np.where(t>onset,np.minimum(k/4,1.)**power,1.)
            paired(f'age_order_{power}_{onset}',selected*adjust)
    return dict(development=True,selected='field8',order_exponents=list(range(-7,5)),
                per_order=per_order,
                metrics=['whole','128','256','wrong128','wrong256','absent128','absent256'],
                values=['mean','positive','trim_top'],variants=rows)


if __name__=='__main__':
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),separators=(',',':'),allow_nan=False))
