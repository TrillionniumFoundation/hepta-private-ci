"""Evaluate every scored file. Training only accesses registered Hepta source folds."""
import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from operand import unpack,extract,POOL
from fit import (ROOT,check,train_data,Model,Data,solve,load,sha,digest,Field,Native,
                 N,LABELS,blend,FLOOR,center,Q,softmax,np,local_update,save)
from gate import TransferGate
from controls import pair
from codepool import interval,verify as verify_old

NAMES=LABELS+('pooled','group_static','smoothed','dual','direct','pole','guarded')
IDX={k:i for i,k in enumerate(NAMES)}


def verify():
    for line in (ROOT/'FREEZE.sha256').read_text().splitlines():
        stamp,path=line.split('  ',1)
        check(sha(ROOT/path)==stamp,'source lock '+path)
    verify_old()
    check(solve()==load(ROOT/'fit.json'),'source fit')


class Transfer:
    """The selected file clock broadcasts one correction across all 32 active keys."""
    def __init__(self,op):
        _,records=train_data()
        self.source=Data(records)
        self.op=op
        self.field=Field('0.1B',op)
        self.dual=self.field.dual[:,:32].sum(1)
        fit=load(ROOT/'fit.json')
        estimate=fit['estimate']
        self.pooled=np.array(estimate['pooled']['weights'])
        self.group_static=blend(estimate,fit['static_best']['fraction'])
        selected=fit['best']
        check(selected['local']==0 and selected['shared']==.5,'chosen scope')
        self.gain=selected['shared']
        self.initial=(1-FLOOR)*blend(estimate,selected['fraction'])+FLOOR/N
        self.init_scores=center(np.log(self.initial))
        self.reset()

    def write(self):
        # The minimum-norm constrained endpoint has rank at most one.
        self.w=np.outer(self.scores.ravel(),self.dual).astype('<f4')

    def reset(self):
        self.model=Model(self.source,self.op)
        self.guard=TransferGate()
        self.slow=np.full(N,Q//2,dtype='i8')
        self.fast=self.slow.copy()
        self.pole=np.zeros(N)
        self.t=self.changes=0
        self.peak=self.logerr=0.
        self.scores=self.init_scores.copy()
        self.pending=None
        self.write()

    def predict(self,j,x):
        check(self.pending is None and type(j) is int and 0<=j<32,'input')
        p=self.model.predict(j,x)
        g=self.model.group
        values=dict(zip(LABELS,p))
        scores=(self.w @ self.field.H[j]).astype(float).reshape(4,N)
        self.peak=max(self.peak,float(abs(scores-self.scores).max()))
        direct=softmax(self.scores[g]) @ p
        phys=softmax(scores[g]) @ p
        self.logerr=max(self.logerr,float(abs(np.log(direct)-np.log(phys)).max()))
        guarded,alpha,failed=self.guard.forecast(p[0],phys,float(g!=3))
        check(g!=3 or np.array_equal(guarded,p[0]),'no support')
        values.update(pooled=self.pooled@p,group_static=self.group_static[g]@p,
                      smoothed=self.initial[g]@p,dual=phys,direct=direct,
                      pole=softmax(self.init_scores[g]+self.gain*self.pole)@p,guarded=guarded)
        arr=np.stack([values[k] for k in NAMES])
        check(arr.min()>0 and abs(arr.sum(1)-1).max()<1e-12,'normalization')
        self.pending=p.copy()
        return arr,g,alpha,failed

    def reveal(self,y):
        check(self.pending is not None and type(y) is int and 0<=y<6,'feedback')
        e=center(np.log(self.pending[:,y]))
        self.slow,self.fast=local_update(self.slow,self.fast,e,self.op,self.t)
        self.pole=(43/96)*self.pole+3*np.tanh(e/4)
        self.scores=self.init_scores+self.gain*(12.8*((self.slow+3*self.fast)/(4*Q)-.5))
        previous=self.w
        self.write()
        self.changes+=int(not np.array_equal(previous,self.w))
        self.t+=1
        self.model.reveal(y)
        self.guard.reveal(y)
        self.pending=None

    def receipt(self):
        response=self.w.astype(float) @ self.field.H.astype(float).T
        final=float(abs(response[:,:32]-self.scores.reshape(-1,1)).max())
        silent=float(abs(response[:,32]).max())
        check(self.pending is None and max(self.peak,self.logerr,final,silent)<2e-4,'physical')
        return dict(matrix=digest(self.w),writes=self.t,changes=self.changes,
                    max_error=self.peak,terminal=final,silent=silent,max_log_error=self.logerr)


def replay(engine,rows,features):
    engine.reset()
    probs,truth,regimes,fractions=[],[],[],[]
    failed=0
    for (_,j,y),x in zip(rows,features,strict=True):
        pred,g,a,stop=engine.predict(j,x)
        probs.append(pred)
        truth.append(y)
        regimes.append(g)
        fractions.append(a)
        failed+=int(stop)
        engine.reveal(y)
    p=np.stack(probs)
    y=np.array(truth)
    losses=-np.log(p[np.arange(len(y)),:,y])
    groups=np.asarray(regimes)
    accepted=np.array(fractions)>0
    excess=losses[:,IDX['guarded']]-losses[:,0]
    check(excess.max()<=np.log(4/3)+1e-12 and interval(excess)<=np.log(2)+1e-9,'risk')
    check(np.all(excess[~accepted]==0.),'fallback')
    return dict(n=len(y),nll=dict(zip(NAMES,losses.mean(0).tolist())),physical=engine.receipt(),
                forecasts=digest(p),accepted=int(accepted.sum()),exact_fallback=failed,
                worst=float(excess.max()),interval=interval(excess)),(losses,p.argmax(2)==y[:,None],groups,accepted)


def summary(records):
    if not records:
        return dict(files=0,n=0,passing=False)
    x,correct,g,accepted=(np.concatenate(parts) for parts in zip(*records,strict=True))
    by=np.stack([r[0].mean(0) for r in records])
    pairs={a:{b:pair(by[:,IDX[a]],by[:,IDX[b]]) for b in NAMES if b!=a} for a in
           ('dual','group_static','guarded')} if len(by)>1 else {}
    sufficient=len(records)>=12 and len(x)>=150
    def passed(a,controls):
        return bool(sufficient and all(pairs[a][b]['nominal'] for b in controls))
    def details(mask):
        if not mask.any():
            return dict(n=0)
        return dict(n=int(mask.sum()),micro=dict(zip(NAMES,x[mask].mean(0).tolist())),
                    correct=dict(zip(NAMES,correct[mask].sum(0).tolist())))
    slices={k:details(g==i) for i,k in enumerate(('same','local','source','novel'))}
    slices.update(accepted=details(accepted),rejected=details(~accepted),all=details(g>=0))
    return dict(files=len(records),n=len(x),macro=dict(zip(NAMES,by.mean(0).tolist())),
                pairs=pairs,slices=slices,sufficient=sufficient,
                baseline=passed('dual',['full_online']),strong=passed('dual',['joint_ratio','pooled','group_static']),
                static=passed('group_static',['full_online','joint_ratio','pooled']),
                dynamics=passed('dual',['smoothed','pole']),guard=passed('guarded',['full_online']),
                passing=passed('dual',['full_online','joint_ratio','pooled','group_static']))


def run(data,out,raw,first,old):
    verify()
    if raw:
        check(first is not None and old is not None,'previous caches')
        extract(raw,first,old,data)
    rows=load(data/'events.json')
    audit=load(data/'audit.json')
    check(list(rows)==list(audit)==[r[0] for r in load(ROOT/'sources.json')['files']],'inventory')
    eligible={k:r for k,r in rows.items() if r}
    samples=unpack(data/'features.npz',eligible)
    records={}
    slices={k:[] for k in ('all','kept','excluded','strict')}
    with TemporaryDirectory() as tmp:
        op=Native(tmp)
        engine=Transfer(op)
        for name,(stream,features) in zip(eligible,samples,strict=True):
            r,table=replay(engine,stream,features)
            reason=audit[name]
            kept=reason['status']=='kept'
            r['status']=reason['status']
            records[name]=r
            slices['all'].append(table)
            slices['kept' if kept else 'excluded'].append(table)
            if kept and reason['score']<.60:
                slices['strict'].append(table)
    reports={k:summary(v) for k,v in slices.items()}
    complete=len(eligible)==len(rows)
    result=dict(seal=sha(ROOT/'FREEZE.sha256'),hia=op.report,field=engine.field.identity,
                complete=complete,unscored=[k for k in rows if k not in eligible],
                statuses=dict(Counter(r['status'] for r in audit.values())),
                passing=complete and reports['all']['passing'] and reports['kept']['passing'],
                reports=reports,files=records)
    save(out,result)
    print(result['statuses'],result['passing'])
    for key,r in reports.items():
        print(key,r['files'],r['n'],r.get('macro'))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    ap.add_argument('--data',type=Path,default=ROOT/'data')
    for k in ('raw','first','old'):
        ap.add_argument('--'+k,type=Path)
    a=ap.parse_args()
    run(a.data,a.out,a.raw,a.first,a.old)
