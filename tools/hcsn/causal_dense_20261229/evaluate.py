"""Paired CPU and GPU evaluation. Run from an immutable trusted checkout."""
import argparse
import json
from pathlib import Path
from time import monotonic
import numpy as np
from mapped import Device,Mapped,open_model,STEM,SIZES,check
from stem import digest
from program import episodes,pick,measure


def actions(x,y):
    return pick(y[:,:,5],x[:,:,16:20].astype(bool))


def compare(a,b):
    return dict(max=float(abs(a-b).max()),different=int(np.count_nonzero(a!=b)),n=a.size)


def eval_inputs():
    data=json.loads((STEM/'reserve.json').read_bytes())
    repo=np.array([r['repo'] for r in data])
    outcome=np.array([[e[2] for e in r['events']] for r in data],np.int32)
    x=np.zeros((len(data),7,32),'f')
    x[:,:,0]=2*outcome[:,:7]-1
    return x,outcome[:,4:],repo


def modified(head,size):
    # Audited derivative of the saved parent, assigned on CPU, never optimized here.
    row=head.copy()
    row[8]*=np.float32(.75)
    row[8,-1]+=np.float32(.225)
    meta=json.loads((STEM/'results'/size/'transfer.json').read_bytes())
    check(meta['parent']==digest(head) and meta['candidate']==digest(row),'readout identity')
    return row


def panel(a,g,b,u):
    _,truth,repo=eval_inputs()
    def score(p):
        loss=(p.astype('d').clip(0,1)-truth)**2
        return dict(brier=float(np.mean([loss[repo==k].mean() for k in np.unique(repo)])),
                    missed=int(((p>=.5)&(truth==0)).sum()),false_alarm=int(((p<.5)&(truth==1)).sum()))
    def record(x,y):
        x=x[:,3:,2,0]
        y=y[:,3:,2,0]
        return dict(cpu=score(x),device=score(y),flips=int(np.count_nonzero((x>=.5)!=(y>=.5))))
    return dict(parent=record(a,g),edited=record(b,u),n=truth.size,groups=len(np.unique(repo)))


def evaluate(size,path,mul):
    w,h=open_model(path,size)
    ref,test=Mapped(size,w),Mapped(size,w,mul)
    heads=modified(ref.head,size)
    rows=[]
    ok=True
    for key,x in [('old',episodes(41297,32,16)),('new',episodes(20261229,32,16)),('workflow',eval_inputs()[0])]:
        def forward(model):
            begin=monotonic()
            values,state=model.run(x)
            scores=model.predict(values)
            edited=None
            if key=='workflow':
                orig=model.head
                model.head=heads
                edited=model.predict(values)
                model.head=orig
            return scores,edited,state,monotonic()-begin
        r,b,s,t=forward(ref)
        y,u,q,v=forward(test)
        item=dict(sample=key,scores=compare(r,y),state=compare(s,q),cpu_seconds=t,device_seconds=v)
        ok=ok and item['scores']['max']<=.0002
        if key=='workflow':
            p=panel(r,y,b,u)
            item.update(panel=p,edited=compare(b,u))
            ok=ok and item['edited']['max']<=.0002 and p['parent']['flips']==p['edited']['flips']==0
        else:
            flips=int(np.count_nonzero(actions(x,r)!=actions(x,y)))
            item.update(flips=flips,cpu=measure(x,r),device=measure(x,y))
            ok=ok and flips==0
        rows.append(item)
    return dict(size=size,sha256=h,weights=path.stat().st_size//4,tensors=len(w),
                calls=getattr(mul,'calls',None),passed=ok,actions_executed=0,results=rows)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('size',choices=SIZES)
    p.add_argument('file',type=Path)
    p.add_argument('lib',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    res=evaluate(a.size,a.file,Device(a.lib))
    check(res['calls']==(4*SIZES[a.size][0]+2)*3+1,'all matrix calls')
    with a.out.open('x') as f:
        json.dump(res,f,indent=2,allow_nan=False)
        f.write('\n')
    print(a.size,res['passed'],res['calls'],[a['scores']['max'] for a in res['results']])
