"""Two-level experiment. Query labels are unavailable to Editor.write()."""
from pathlib import Path
import sys
from math import comb
import numpy as np
from scipy.special import log_softmax,softmax

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'causal_bytes_20261229'),str(HERE.parent/'causal_text_controls_20261229')]
from byte_model import events,load,Native,check,digest,save
from stem import rest,law,step,word,Q
from counts import Interpolated

K=np.array([.5,2,8,32,128,512,2048])
TOL=.0001


def pieces(book,index):
    check(len(book)>=40000 and 1<=index<=4,'book size or episode')
    start=index*len(book)//5
    def at(i):
        chunks=[book[j:j+65] for j in range(i,i+2048,64)]
        check(len(chunks)==32 and all(len(s)==65 for s in chunks),'piece')
        return chunks
    return at(start),at(start+2561)


class Family:
    def __init__(self,op,size='0.1B'):
        m,f,w=load(size)
        d=m.d
        h=np.concatenate([m.run(events(np.arange(j,min(d,j+128))[:,None]),native=op)[0][:,0,:]
                          for j in range(-1,d,128)])
        self.h=h
        self.f=f
        self.ih=np.linalg.inv(h.astype('d'))
        self.kind=np.zeros(d,'i')
        root=np.arange(d,dtype='i')
        for (tag,wordform),idx in f.index.items():
            root[idx]=ord(wordform[-1])
            self.kind[idx]=1 if tag=='p' else 2
        self.parents={'M1':w,'M0':self.fit(np.vstack([f.bias,f.y[root]]))}
        self.base={k:h@v.T for k,v in self.parents.items()}
        check(np.max(abs(self.base['M1'][1:]-f.y))<TOL,'M1 identity')
        check(np.max(abs(self.base['M0'][1:]-f.y[root]))<TOL,'M0 identity')
        self.p0={k:softmax(v[1:].astype('d'),axis=1) for k,v in self.base.items()}

    def fit(self,z):
        return np.ascontiguousarray((self.ih@z).T,dtype='<f4')

    def view(self,windows):
        return np.concatenate([self.f.encode(row[:-1]) for row in windows])

    def observe(self,windows):
        return np.concatenate([np.frombuffer(row[1:],dtype='u1') for row in windows])

    def support(self,windows):
        x=self.view(windows)
        y=self.observe(windows)
        c=np.zeros_like(self.f.y)
        np.add.at(c,(x,y),1.)
        return c

    def laws(self,name,c):
        # Probabilities for the 7 possible edit strengths at every key.
        return (c[:,None,:]+K[None,:,None]*self.p0[name][:,None,:])/(c.sum(1)[:,None,None]+K[None,:,None])

    def write(self,name,c,laws,alpha):
        check(np.all(alpha>0) and np.allclose(alpha.sum(1),1.),'invalid mixing coefficients')
        target=np.log(np.einsum('skv,sk->sv',laws,alpha[self.kind]))
        target-=target.mean(1,keepdims=True)
        touched=c.sum(axis=1)>0
        parent=self.parents[name]
        # Inverse columns are dual to the actual static response keys.
        ix=1+np.flatnonzero(touched)
        diff=target[touched]-self.h[ix].astype('d')@parent.T
        w=np.ascontiguousarray(parent.astype('d')+(self.ih[:,ix]@diff).T,dtype='<f4')
        measured=self.h@w.T
        expected=self.base[name].copy().astype('d')
        expected[ix]=target[touched]
        error=np.max(np.abs(measured-expected),axis=1)
        check(np.max(error)<TOL,'physical readout tolerance')
        return log_softmax(measured[1:].astype('d'),axis=1),dict(
            matrix=digest(w),delta=float(np.linalg.norm(w-parent)),keys=len(ix),
            protected=float(error[np.r_[True,~touched]].max()),edited=float(error[ix].max()))


class Teacher:
    def __init__(self,op):
        self.op=op
        self.hist=[]
        self.b,self.a=[np.full((3,7),int(q*Q),dtype='i8') for q in rest()]

    def update(self,losses,n):
        self.hist.append((losses.copy(),n.copy()))
        drive=np.clip(.18+2*(losses.mean(1,keepdims=True)-losses),-.6,.8)
        q=tuple(word(v) for v in law(drive,np.full_like(drive,2.)))
        b,a=step(q,self.b,self.a) if self.op is None else self.op(q,self.b,self.a,0,len(self.hist))
        enabled=n>=16
        self.b[enabled]=b[enabled]
        self.a[enabled]=a[enabled]

    def mix(self):
        return softmax(16*(self.b-self.a)/Q,axis=1)

    def controls(self):
        last=Teacher(self.op)
        if self.hist: last.update(*self.hist[-1])
        summed=np.zeros((3,7)); count=np.zeros((3,1))
        for loss,n in self.hist:
            use=n>=16
            summed[use]+=loss[use]*n[use,None]
            count[use]+=n[use,None]
        return {'A1':self.mix(),'A0':np.full((3,7),1/7),'last':last.mix(),
                'pooled':softmax(-16*summed/np.maximum(1,count),axis=1)}


def evaluate(family,op,book):
    teachers={name:Teacher(op) for name in family.parents}
    trajectory=[]
    for index in range(1,5):
        support,query=pieces(book,index)
        c=family.support(support)
        wb=Interpolated(support)
        states=family.view(query)
        kinds=family.kind[states]
        n=np.bincount(kinds,minlength=3)
        rec={'episode':index,'groups':n.tolist(),'models':{}}
        # Construct every physical edit in this episode first. No ground-truth
        # continuation, label, query utility, or unseen-context frequency is an input.
        candidates={}
        for key,teacher in teachers.items():
            laws=family.laws(key,c)
            policy=teacher.controls()
            written={tag:family.write(key,c,laws,alpha) for tag,alpha in policy.items()}
            candidates[key]=(laws,policy,written)
        y=family.observe(query)
        for key,teacher in teachers.items():
            laws,policy,written=candidates[key]
            prob=laws[states,:,y]
            loss=-np.log(prob)
            by_class=np.array([loss[kinds==g].sum(0)/max(1,n[g]) for g in range(3)])
            metrics={'no_edit':float(-np.log(family.p0[key][states,y]).mean())}
            receipts={}
            for tag,(z,receipt) in written.items():
                metrics[tag]=float(-z[states,y].mean())
                direct=-np.log((prob*policy[tag][kinds]).sum(1))
                receipt['direct']=float(direct.mean())
                receipt['largest_gap']=float(np.max(abs(z[states,y]+direct)))
                check(receipt['largest_gap']<2*TOL,'physical/direct mismatch')
                receipts[tag]=receipt
            rec['models'][key]=dict(metrics=metrics,receipts=receipts,
               strengths=loss.mean(0).tolist(),group_losses=by_class.tolist(),
               inherited=policy['A1'].tolist(),before=digest(np.stack((teacher.b,teacher.a))))
            if index<4: teacher.update(by_class,n)
        total=0.
        for row in query:
            for j in range(1,len(row)):
                total-=np.log(wb.predict_all(row[:j])[5][row[j]])
        rec['wb5']=total/len(y)
        trajectory.append(rec)
    return trajectory


def paired(delta):
    a=np.asarray(delta)
    better=int(np.sum(a<-1e-10))
    worse=int(np.sum(a>1e-10))
    n=better+worse
    p=min(1.,2*sum(comb(n,i) for i in range(min(better,worse)+1))/2**n)
    omit=(a.sum()-a)/(len(a)-1)
    return dict(n=len(a),win=better,loss=worse,mean=float(a.mean()),p=p,
            omit=[float(omit.min()),float(omit.max())],
            passing=bool(len(a)>=12 and a.mean()<-.001 and p<.05 and omit.max()<0))


def summary(records):
    last=[r[-1] for r in records]
    out={'wb5':np.mean([r['wb5'] for r in last])}
    base={}
    for m in ('M0','M1'):
        t=[r['models'][m] for r in last]
        val={k:np.array([r['metrics'][k] for r in t]) for k in t[0]['metrics']}
        base[m]=val['A1']-val['A0']
        comparisons={k:paired(val['A1']-v) for k,v in val.items() if k!='A1'}
        comparisons['wb5']=paired(val['A1']-[r['wb5'] for r in last])
        out[m]=dict(means={k:float(x.mean()) for k,x in val.items()},comparisons=comparisons,
                    posthoc_fixed=np.mean([r['strengths'] for r in t],axis=0).tolist(),
                    physical_minus_direct=float(val['A1'].mean()-np.mean([r['receipts']['A1']['direct'] for r in t])))
    out['interaction']=paired(base['M1']-base['M0'])
    all_receipts=[v for run in records for episode in run for model in episode['models'].values()
                  for v in model['receipts'].values()]
    out['edits']=len(all_receipts)
    out['worst']={k:max(r[k] for r in all_receipts) for k in ('largest_gap','edited','protected','delta')}
    return out
