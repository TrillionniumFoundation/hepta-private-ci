"""Only completed streams may change the persistent forecast calibrator."""
from base import *
from fit_residual import route,fit
from history import pack,save
from condition import Field,digest,Native,sha
from gate import TransferGate
from scipy.special import softmax

FIT=load(HERE/'fit.json')
SPEC=FIT['winner']
DIRECT=FIT['direct_count']
check(SPEC['scope']==DIRECT['scope']=='detailed','selected addresses')
T=SPEC['power']
NAMES=('original_group','original_pole','original_dual',
       'fixed_group','fixed_pole','fixed_dual',
       'count_online','count_group','count_pole','count_dual',
       'temperature','count_mix','frozen_correction','pole_correction',
       'edited','formula','guarded')
IDX={name:i for i,name in enumerate(NAMES)}


def training(files):
    real=np.zeros((2,768,6))
    forecast=real.copy()
    for keys,p,y in files:
        for lane in (0,1):
            prob=p[:,3-lane]
            ix=route(keys,prob,'detailed')
            np.add.at(real[lane],(ix,y),1.)
            np.add.at(forecast[lane],ix,prob)
    return real,forecast


def rebuild(dest):
    data,files=support_pass()
    check(fit(files)==FIT,'source selection')
    real,forecast=training(files)
    check(data.raw.count.sum()==57061 and np.all(real.sum((1,2))==44827),'source counts')
    with dest.open('xb') as out:
        np.savez_compressed(out,actual=real,expected=forecast)


def bias(count,total):
    k=SPEC['pseudo']
    raw=SPEC['gain']*np.log((count+k)/(total+k))
    return raw-raw.mean(axis=-1,keepdims=True)


def combine(p,z,temp=T):
    return softmax(temp*np.log(p)+z)


def project(z):
    # Address is the column, each block of six rows corresponds to group and top guess.
    return z.reshape(24,32,6).transpose(0,2,1).reshape(144,32)


class Calibrator:
    def __init__(self,field,actual,expected):
        self.h=field.H
        self.dual=field.dual[:,:32]
        self.count,self.expected=actual.copy(),expected.copy()
        self.z=bias(actual,expected)
        self.initial_z=self.z[0].copy()
        self.W=(project(self.z[0])@self.dual.T).astype('<f4')
        self.start=None
        self.pending=None
        self.files=0

    def begin(self):
        check(self.start is None and self.pending is None,'file open')
        self.start=digest(self.W)
        self.n=self.peak=self.log_gap=0
        self.dc=np.zeros_like(self.count)
        self.de=np.zeros_like(self.expected)
        self.guard=TransferGate()

    def predict(self,j,g,dual,pole):
        check(self.start is not None and self.pending is None,'awaiting feedback')
        check(0<=j<32 and 0<=g<4 and all(p.shape==(6,) and p.min()>0 and abs(p.sum()-1)<1e-12
                                        for p in (dual,pole)),'candidate')
        block=g*6+int(dual.argmax())
        idx=block*32+j
        other=(g*6+int(pole.argmax()))*32+j
        physical=(self.W[6*block:6*(block+1)]@self.h[j]).astype(float)
        self.peak=max(self.peak,float(abs(physical-self.z[0,idx]).max()))
        edited=combine(dual,physical)
        formula=combine(dual,self.z[0,idx])
        self.log_gap=max(self.log_gap,float(abs(np.log(edited)-np.log(formula)).max()))
        prior=combine(dual,0.,DIRECT['power'])
        freq=normalized(self.count[0,idx]+DIRECT['pseudo']*prior)
        active=bool(self.count[0,idx].sum())
        guarded,amount,failed=self.guard.forecast(dual,edited,float(active))
        check(amount>0 or np.array_equal(guarded,dual),'fallback')
        self.pending=(idx,other,dual.copy(),pole.copy())
        return dict(temperature=combine(dual,0.,FIT['temperature']['power']),count_mix=freq,
                    frozen_correction=combine(dual,self.initial_z[idx]),
                    pole_correction=combine(pole,self.z[1,other]),
                    edited=edited,formula=formula,guarded=guarded), (active,amount>0,failed)

    def reveal(self,y):
        check(self.pending is not None and type(y) is int and 0<=y<6,'feedback')
        idx,other,p,q=self.pending
        self.guard.reveal(y)
        for k,address,v in ((0,idx,p),(1,other,q)):
            self.dc[k,address,y]+=1
            self.de[k,address]+=v
        self.pending=None
        self.n+=1

    def finish(self):
        check(self.pending is None and self.start is not None and self.n>0 and
              self.start==digest(self.W),'early update')
        self.count+=self.dc
        self.expected+=self.de
        self.z=bias(self.count,self.expected)
        selected=self.dc[0].sum(1)>0
        nblocks=np.unique(np.flatnonzero(selected)//32)
        before=self.W.astype(float)@self.h.astype(float).T
        target=project(self.z[0])
        # Correct only touched output blocks/keys, protecting the remaining responses.
        for block in nblocks:
            ids=np.flatnonzero(selected[32*block:32*(block+1)])
            rows=slice(6*block,6*(block+1))
            residual=target[rows][:,ids]-before[rows][:,ids]
            self.W[rows]=(self.W[rows].astype(float)+residual@self.dual[:,ids].T).astype('<f4')
        after=self.W.astype(float)@self.h.astype(float).T
        active=project(np.tile(selected[:,None],(1,6)))
        untouched=np.column_stack([~active,np.ones(144,bool)])
        error=float(abs(target-after[:,:32]).max())
        silent=float(abs(after[:,32]).max())
        drift=float(abs((after-before)[untouched]).max())
        check(max(error,silent,drift,self.peak,self.log_gap)<2e-4,'physical error')
        receipt=dict(before=self.start,after=digest(self.W),touched=int(selected.sum()),peak=self.peak,
                     error=error,silent=silent,protected=drift,log_gap=self.log_gap,n=self.n,
                     previous=int(self.count[0].sum())-self.n)
        self.start=None
        self.files+=1
        return receipt


if __name__=='__main__':
    import argparse
    from pathlib import Path
    arg=argparse.ArgumentParser()
    arg.add_argument('out',type=Path)
    rebuild(arg.parse_args().out)
