"""Read the two existing 0.1B endpoints. No hyperparameter selection or refitting."""
from selection import PREVIOUS,HERE,load,check,unpack
from final_trial import (verify as prior_verify,Data,Field,Calibrator,Proposer,train_data,support,
                         digest,commit,Native,sha,interval)
from editor import combine,bias,project,FIT,DIRECT
from gate import TransferGate
from online import normalized
import numpy as np

METHODS=('p128_group','p128_pole','p128_dual','p128_head','p128_formula',
         'endpoint_online','endpoint_group','endpoint_pole','endpoint_dual',
         'endpoint_temperature','endpoint_count','endpoint_pole_head','endpoint',
         'endpoint_formula','endpoint_guarded','rolling_group','rolling_pole','rolling_dual',
         'rolling_frozen','rolling_pole_head','rolling','rolling_formula','rolling_guarded')
INDEX={k:i for i,k in enumerate(METHODS)}


def verify():
    prior_verify()
    for base,lock in [(HERE,'FREEZE.sha256'),(PREVIOUS,'RESULTS.sha256')]:
        for line in (base/lock).read_text().splitlines():
            h,path=line.split('  ',1)
            check(sha(base/path)==h,'seal '+path)


class Frozen:
    def __init__(self,field,profile,expected_matrix):
        self.field=field
        with np.load(PREVIOUS/profile,allow_pickle=False) as f:
            self.actual=f['actual']
            self.expected=f['expected']
            self.z=bias(self.actual,self.expected)
            self.W=(f['weights'] if 'weights' in f else
                    (project(self.z[0])@field.dual[:,:32].T).astype('<f4'))
        check(digest(self.W)==expected_matrix,'physical identity')
        self.W.flags.writeable=False
        self.identity=expected_matrix

    def predict(self,j,g,p,q):
        block=g*6+int(p.argmax())
        addr=block*32+j
        other=(6*g+int(q.argmax()))*32+j
        physical=(self.W[6*block:6*(block+1)]@self.field.H[j]).astype(float)
        endpoint=combine(p,physical)
        formula=combine(p,self.z[0,addr])
        counts=self.actual[0,addr]
        freq=normalized(counts+DIRECT['pseudo']*combine(p,0.,DIRECT['power']))
        single=combine(q,self.z[1,other])
        temp=combine(p,0.,FIT['temperature']['power'])
        gap=float(abs(np.log(endpoint)-np.log(formula)).max())
        check(gap<2e-4,'direct')
        return endpoint,formula,single,temp,freq,bool(counts.sum()),gap


class Receiver:
    def __init__(self,op):
        self.op=op
        _,base=train_data()
        first=base+[(r,x) for _,r,x in support()]
        self.old=Data(first)
        final=load(PREVIOUS/'data/events.json')
        self.records=first+unpack(PREVIOUS/'data/features.npz',final)
        self.end=Data(self.records)
        check(len(first)==228 and len(self.records)==375 and self.old.raw.count.sum()==57061 and
              self.end.raw.count.sum()==106170,'source budgets')
        field=Field('0.1B',op)
        previous=load(PREVIOUS/'report.json')
        final_id=list(previous['files'].values())[-1]['editor']['after']
        self.a=Frozen(field,'prior.npz',previous['initial'])
        self.b=Frozen(field,'final.npz',final_id)
        self.identity=dict(field=field.identity,prior=self.a.identity,final=self.b.identity)
        self.field=field
        self.moving=None

    def reset_repository(self):
        self.moving=None
        self.moving=Data(self.records)
        self.editor=Calibrator(self.field,self.b.actual,self.b.expected)
        self.editor.W=self.b.W.copy()
        check(digest(self.editor.W)==self.b.identity and self.moving.raw.count.sum()==106170,
              'repository reset')

    def replay(self,rows,side):
        fixed_prior=Proposer(self.old)
        fixed=Proposer(self.end,self.op)
        online=Proposer(self.moving)
        gate=TransferGate()
        predictions=[]
        labels=[]
        flags=[]
        self.editor.begin()
        peak=0.
        prior=int(self.moving.raw.count.sum())
        for (_,j,y),x in zip(rows,side,strict=True):
            ga,a=fixed_prior.predict(j,x)
            gb,b=fixed.predict(j,x)
            gc,c=online.predict(j,x)
            old,oldref,_,_,_,_,err=self.a.predict(j,ga,a[3],a[2])
            end,ref,pole,temp,freq,support0,gap=self.b.predict(j,gb,b[3],b[2])
            peak=max(peak,err,gap)
            protected,rate,_=gate.forecast(b[3],end,float(support0))
            edited,status=self.editor.predict(j,gc,c[3],c[2])
            if self.editor.files==0:
                check(np.array_equal(c,b) and np.array_equal(edited['edited'],end),'starting equality')
            values=np.stack([*a[1:],old,oldref,*b,temp,freq,pole,end,ref,protected,
                             *c[1:],edited['frozen_correction'],edited['pole_correction'],
                             edited['edited'],edited['formula'],edited['guarded']])
            check(values.shape==(len(METHODS),6) and values.min()>0 and abs(values.sum(1)-1).max()<1e-12,
                  'probability')
            predictions.append(values)
            flags.append((support0,rate>0,status[0],status[1]))
            labels.append(y)
            gate.reveal(y)
            self.editor.reveal(y)
            for model in (fixed_prior,fixed,online):
                model.reveal(y)
        p=np.stack(predictions)
        y=np.asarray(labels)
        nll=-np.log(p[np.arange(len(y)),:,y])
        correct=p.argmax(2)==y[:,None]
        gates=np.asarray(flags)
        guard={}
        for i,(name,baseline) in enumerate([('endpoint_guarded','endpoint_dual'),
                                          ('rolling_guarded','rolling_dual')]):
            extra=nll[:,INDEX[name]]-nll[:,INDEX[baseline]]
            use=gates[:,2*i+1]
            check(interval(extra)<=np.log(2)+1e-9 and extra.max()<=np.log(4/3)+1e-12 and
                  np.all(extra[~use]==0),'risk')
            guard[name]=dict(accepted=int(use.sum()),eligible=int(gates[:,2*i].sum()),
                             interval=interval(extra),worst=float(extra.max()))
        check(self.end.raw.count.sum()==106170 and self.old.raw.count.sum()==57061 and
              self.moving.raw.count.sum()==prior and self.editor.count[0].sum()+12234==prior,
              'delayed update')
        receipt=self.editor.finish()
        commit(self.moving,rows,side)
        check(digest(self.a.W)==self.a.identity and digest(self.b.W)==self.b.identity,'frozen')
        saved=dict(previous=prior,n=len(y),outputs=digest(p),receipt=receipt,peak=peak,guard=guard,
                   nll=dict(zip(METHODS,nll.mean(0).tolist())),correct=dict(zip(METHODS,correct.sum(0).tolist())))
        return saved,(nll,correct,gates)
