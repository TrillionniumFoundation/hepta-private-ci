"""Fixed path stream. The predictor takes only the key and previous operand evidence."""
import argparse
from pathlib import Path
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from tempfile import TemporaryDirectory
from history import HERE,PREV,register,references,cached,masked,audit,pack,unpack,load,save,check
from editor import (Calibrator,Native,Field,Proposer,Data,support,train_data,sha,commit,
                    NAMES,IDX,digest,FIT,np)
from codepool import interval
from controls import pair


def prepare_audit():
    global known
    known=references()


def inspect(name,pattern):
    # Single ordered worker. It only gets masked keys after the file was scored.
    rows=None if pattern is None else [(0,x,0) for x in pattern]
    return audit(rows,known,name)


def verify():
    for folder in (HERE,PREV,PREV.parent/'causal_codepool_20261229',
                   PREV.parent/'causal_online_20261229',PREV.parent/'causal_transfer_20261229'):
        for line in (folder/'FREEZE.sha256').read_text().splitlines():
            h,f=line.split('  ',1)
            check(sha(folder/f)==h,'dependency '+f)
    check(register()==load(HERE/'sources.json'),'frozen inventory')


class Stream:
    def __init__(self,op):
        self.op=op
        _,src=train_data()
        self.original=Data(src)
        expanded=src+[(r,x) for _,r,x in support()]
        self.fixed=Data(expanded)
        self.rolling=Data(expanded)
        self.field=Field('0.1B',op)
        with np.load(HERE/'prior.npz',allow_pickle=False) as z:
            self.edit=Calibrator(self.field,z['actual'],z['expected'])
        check(self.fixed.raw.count.sum()==57061 and self.edit.count[0].sum()==44827,'initial')

    def score(self,rows,side):
        self.edit.begin()
        old=Proposer(self.original)
        start=Proposer(self.fixed)
        current=Proposer(self.rolling,self.op)
        targets=[]
        predictions=[]
        flags=[]
        prior_n=int(self.rolling.raw.count.sum())
        for (_,j,y),x in zip(rows,side,strict=True):
            _,first=old.predict(j,x)
            _,second=start.predict(j,x)
            g,third=current.predict(j,x)
            extras,info=self.edit.predict(j,g,third[3],third[2])
            proposal=np.vstack([first[1:],second[1:],third,*[extras[k] for k in NAMES[10:]]])
            check(proposal.shape==(len(NAMES),6) and proposal.min()>0 and
                  abs(proposal.sum(1)-1).max()<1e-12,'distribution')
            predictions.append(proposal)
            flags.append(info)
            targets.append(y)
            self.edit.reveal(y)
            for model in (old,start,current):
                model.reveal(y)
        p=np.stack(predictions)
        y=np.array(targets)
        loss=-np.log(p[np.arange(len(y)),:,y])
        hit=p.argmax(axis=2)==y[:,None]
        eligible,accepted,fallback=np.array(flags).T
        excess=loss[:,IDX['guarded']]-loss[:,IDX['count_dual']]
        check(interval(excess)<=np.log(2)+1e-9 and excess.max()<=np.log(4/3)+1e-12 and
              np.all(excess[~accepted]==0.),'risk')
        check(self.rolling.raw.count.sum()==prior_n and prior_n==12234+self.edit.count[0].sum(),'early change')
        # The file is fully scored. Only now can its labels affect subsequent files.
        receipt=self.edit.finish()
        commit(self.rolling,rows,side)
        info=dict(n=len(y),previous_labels=prior_n,editor=receipt,outputs=digest(p),
                  nll=dict(zip(NAMES,loss.mean(0).tolist())),correct=dict(zip(NAMES,hit.sum(0).tolist())),
                  gate=dict(max_excess=float(excess.max()),interval=interval(excess),
                            accepted=int(accepted.sum()),eligible=int(eligible.sum()),fallback=int(fallback.sum())))
        return info,(loss,hit,eligible,accepted)


def summary(tables):
    if not tables:
        return dict(n=0,files=0,passing=False)
    losses,hits,eligible,accepted=(np.concatenate(v) for v in zip(*tables,strict=True))
    macro=np.stack([v[0].mean(0) for v in tables])
    def slice_info(mask):
        row=dict(n=int(mask.sum()))
        if mask.any():
            row.update(nll=dict(zip(NAMES,losses[mask].mean(0).tolist())),
                       correct=dict(zip(NAMES,hits[mask].sum(0).tolist())))
        return row
    pairs={a:{b:pair(macro[:,IDX[a]],macro[:,IDX[b]]) for b in NAMES if b!=a}
           for a in ('edited','pole_correction','guarded','count_dual')} if len(tables)>1 else {}
    sufficient=len(tables)>=12 and len(losses)>=150
    def beats(a,*bs):
        return bool(sufficient and all(pairs[a][b]['nominal'] for b in bs))
    source=beats('edited','original_group','original_pole','fixed_group','fixed_pole','fixed_dual')
    simple=beats('edited','count_group','count_pole','count_dual','temperature','count_mix')
    inherited=beats('edited','frozen_correction')
    return dict(n=len(losses),files=len(tables),sufficient=sufficient,source=source,simple=simple,
        inherited=inherited,passing=source and simple and inherited,dual=beats('edited','pole_correction'),
        counts=beats('count_dual','fixed_dual'),guard=beats('guarded','count_dual'),
        pairs=pairs,macro=dict(zip(NAMES,macro.mean(0).tolist())),
        slices={k:slice_info(m) for k,m in [('all',eligible|~eligible),('eligible',eligible),
                ('unseen',~eligible),('accepted',accepted),('rejected',~accepted)]})


def streams(data,raw):
    inventory=register()['files']
    if raw is not None:
        for name,h,n in inventory:
            rows,side=cached(raw,name,h,n)
            yield name,rows,side
    else:
        panel=load(data/'events.json')
        check(list(panel)==[row[0] for row in inventory],'replay order')
        side=iter(unpack(data/'features.npz',{k:v for k,v in panel.items() if v}))
        for name,rows in panel.items():
            yield name,rows,next(side)[1] if rows else []


def run(out,data,raw):
    verify()
    names=[]
    runs={}
    tables={}
    records={}
    features=[]
    jobs={}
    with TemporaryDirectory() as tmp, ProcessPoolExecutor(max_workers=1,mp_context=get_context('spawn'),
                                                         initializer=prepare_audit) as worker:
        op=Native(tmp)
        engine=Stream(op)
        initial=digest(engine.edit.W)
        for i,(name,rows,side) in enumerate(streams(data,raw)):
            names.append(name)
            if rows:
                runs[name],tables[name]=engine.score(rows,side)
            if raw is not None:
                records[name]=rows
                features.extend(side)
                jobs[name]=worker.submit(inspect,name,masked(rows) if rows is not None else None)
            if (i+1)%25==0:
                print('files scored',i+1,'diagnostics complete',sum(f.done() for f in jobs.values()),flush=True)
        if raw is not None:
            audit_rows={k:r.result() for k,r in jobs.items()}
            data.mkdir(exist_ok=False)
            save(data/'events.json',records)
            pack(data/'features.npz',features)
            save(data/'audit.json',audit_rows)
        else:
            audit_rows=load(data/'audit.json')
    check(names==list(audit_rows) and len(names)==147,'identity')
    sections={k:[] for k in ('all','kept','excluded','strict','first73','last74')}
    for i,name in enumerate(names):
        if name not in tables:
            continue
        result=audit_rows[name]
        runs[name]['status']=result['status']
        keep=result['status']=='kept'
        sections['all'].append(tables[name])
        sections['first73' if i<73 else 'last74'].append(tables[name])
        sections['kept' if keep else 'excluded'].append(tables[name])
        if keep and result['score']<.60:
            sections['strict'].append(tables[name])
    stats={k:summary(rows) for k,rows in sections.items()}
    report=dict(seal=sha(HERE/'FREEZE.sha256'),hia=op.report,field=engine.field.identity,initial=initial,
                unscored=[k for k in names if k not in tables],files=runs,sections=stats,
                statuses=dict(Counter(a['status'] for a in audit_rows.values())),
                complete=len(tables)==147,passing=len(tables)==147 and stats['all']['passing'] and stats['kept']['passing'])
    save(out,report)
    print(report['statuses'],report['passing'])
    for k,s in stats.items():
        print(k,s['n'],s['files'],s.get('macro'))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('--data',type=Path,default=HERE/'data')
    p.add_argument('--raw',type=Path)
    a=p.parse_args()
    run(a.out,a.data,a.raw)
