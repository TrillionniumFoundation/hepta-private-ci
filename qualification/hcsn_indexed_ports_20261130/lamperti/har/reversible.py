"""Decode a stable four-port boundary wire and check the original wire for an exact fold."""
import argparse
import io
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
from scipy.optimize import brentq
from har import PriceTable, event, signals, moments, soft_distances, fit


class Wire:
    def __init__(self,table,stable):
        self.table=table
        self.coord,_=table.metrics(np.zeros(2),False)
        self.offset,self.strength=(.92,.08) if stable else (.65,.70)
        self.repeats=np.array([0,0,1,2])
        self.active=np.array([.5,1.2,1.5,2.4])-self.repeats*.08
        self.reset=self.z(.2)
    def z(self,x):
        return np.interp(x,self.table.grid,self.coord)
    def g(self,u):
        return np.log(self.offset+self.strength*event(self.z(np.expm1(u)),.8)[0])
    def dg(self,u):
        x=np.expm1(u)
        p,dp=event(self.z(x),.8)
        k=np.clip(np.searchsorted(self.table.grid,x,side='right')-1,0,len(self.coord)-2)
        slope=(self.coord[k+1]-self.coord[k])/(self.table.grid[k+1]-self.table.grid[k])
        return self.strength*dp*slope*(1+x)/(self.offset+self.strength*p)
    def forward(self,x):
        u=np.log1p(x)
        v=np.roll(u,-1,axis=-1)-self.g(u)
        margin=np.clip(np.expm1(v),0,1.8)
        return event(self.z(margin)+self.repeats*self.reset,self.active)[0],v
    def inverse(self,p):
        lo=np.zeros_like(p);hi=np.full_like(p,1.8)
        for _ in range(54):
            mid=(lo+hi)/2
            pm=event(self.z(mid)+self.repeats*self.reset,self.active)[0]
            lo,hi=np.where(pm>p,mid,lo),np.where(pm>p,hi,mid)
        v=np.log1p((lo+hi)/2)
        low=np.log1p(.04);high=np.log1p(.76);u=np.full_like(v,(low+high)/2)
        for i in range(120):
            nxt=np.roll(v+self.g(np.clip(u,low,high)),1,axis=-1)
            if np.max(abs(nxt-u))<2e-14:
                break
            u=nxt
        return np.expm1(nxt),i+1
    def geometry(self,x):
        u=np.log1p(x)
        d=self.dg(u)
        perm=np.roll(np.eye(4),1,axis=1)
        J=np.broadcast_to(perm,(*d.shape[:-1],4,4)).copy()
        ind=np.arange(4);J[...,ind,ind]-=d
        s=np.linalg.svd(J,compute_uv=False)
        packet,v=self.forward(x)
        active=np.all(v>0,axis=-1)
        cond=s[...,0]/s[...,-1]
        return dict(max_empirical_abs_gprime=float(abs(d).max()), empirical_fourport_active_fraction=active.mean(),
                    fourport_wall_projections=int(np.sum(~active)),fourports=int(active.size),
                    preprojection_condition_quantiles=np.quantile(cond,[0,.5,.95,.99,1]).tolist(),
                    preprojection_min_singular=float(s[...,-1].min()),
                    preprojection_near_fold_fraction=float(np.mean(s[...,-1]<.01)))
    def find_collision(self):
        u=np.linspace(np.log1p(.04),np.log1p(.76),4097)
        h=u+self.g(u);k=np.argmin(h)
        if k==0 or k==len(h)-1:
            return None
        level=(h[k]+min(h[0],h[-1]))/2
        f=lambda a: a+self.g(a)-level
        a=brentq(f,u[0],u[k],xtol=5e-16);b=brentq(f,u[k],u[-1],xtol=5e-16)
        pair=np.expm1([[a,b,a,b],[b,a,b,a]])
        packet,v=self.forward(pair)
        return dict(physical_margin_pairs=pair.tolist(),log_second_margins=v.tolist(),packet=packet.tolist(),
                    max_packet_diff=float(abs(packet[0]-packet[1]).max()),
                    max_input_difference=float(abs(pair[0]-pair[1]).max()))


def head(train,test,labels):
    a=train.reshape(len(train),-1);b=test.reshape(len(test),-1)
    mu,sd,w,c=fit(a,labels)
    return (b-mu)/sd@w+c


def main():
    ap=argparse.ArgumentParser();ap.add_argument('archive',type=Path);ap.add_argument('table',type=Path)
    ap.add_argument('out',type=Path);args=ap.parse_args()
    with ZipFile(args.archive) as outer:
        with ZipFile(io.BytesIO(outer.read('UCI HAR Dataset.zip'))) as d:
            panels=[signals(d,split) for split in ('train','test')]
    table=PriceTable(args.table.read_bytes());original=Wire(table,False);stable=Wire(table,True)
    raw,sub,ys,ind=list(zip(*panels))
    mu,sd=moments(raw[0]);x=[soft_distances(a,mu,sd) for a in raw]
    packets=[stable.forward(q)[0] for q in x]
    recover=[stable.inverse(p) for p in packets]
    err=[abs(q-r[0]) for q,r in zip(x,recover)]
    # Compare at the actual pre-sigmoid clipped z scores supplied to the packet.
    undo=lambda q: np.clip(np.log((q-.04)/(.76-q)),-8,8)
    decoded=[undo(r[0]) for r in recover]
    raw_clipped=[np.clip((a-mu)/sd,-8,8) for a in raw]
    oracle=head(*raw_clipped,ys[0]);rec=head(*decoded,ys[0]);new=head(*packets,ys[0])
    labels=ys[1]
    accuracy=lambda p:np.mean(p.argmax(1)==labels)
    collision=original.find_collision()
    assert collision and collision['max_packet_diff']<1e-12 and collision['max_input_difference']>1e-2
    assert stable.find_collision() is None
    orig_geometry=original.geometry(x[1]);stable_geometry=stable.geometry(x[1])
    reference_bound=.08/.92*2/np.sqrt(2*np.pi*.8)*1.76/.22
    output=dict(original=orig_geometry,reversible=stable_geometry,original_collision=collision,
                stable_analytic_lipschitz_upper_bound=reference_bound,
                recovered_iterations=[r[1] for r in recover],
                max_margin_error_by_split=[float(e.max()) for e in err],
                held_margin_abs_error_quantiles=np.quantile(err[1],[0,.5,.99,1]).tolist(),
                oracle_clipped_stat_accuracy=accuracy(oracle),decoded_clipped_stat_accuracy=accuracy(rec),
                stable_packet_direct_accuracy=accuracy(new),oracle_decoded_max_logit_error=float(abs(oracle-rec).max()),
                oracle_decoded_decision_disagreements=int(np.sum(oracle.argmax(1)!=rec.argmax(1))),
                test_clipped_input_fraction=float(np.mean(np.abs((raw[1]-mu)/sd)>8)))
    output['registered_preservation_pass']=max(output['max_margin_error_by_split'])<1e-7 and output['oracle_decoded_decision_disagreements']==0
    args.out.write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
