"""Exact conditional wall Jacobians and causal latency of price-state interventions."""
import argparse
import json
import sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'wire'))
import study

def step(frame,c,s):
    feedback,force,grid,cuts,reset,equity,risk,wi,bias,wr=c
    live,wall,fired,e,p=s
    sig=np.tanh(frame@wi.T+bias+wall@wr.T+feedback*fired)
    mark=np.log1p(study.GAIN*sig)
    gain=np.logaddexp(0,force)
    center=np.divide(live@grid,live.sum(-1),out=np.full_like(wall,.3),where=live.sum(-1)>0)
    drift=(.08-.02-.23**2/2-.7*sig+gain[:,0]*np.tanh(np.maximum(e,0)/20)*(.30-center)
           -gain[:,1]*np.tanh(np.maximum(p,0)/20)+(wall-mark)/.25)
    trans,hit=study.kernel(grid,cuts,drift)
    nxt=(live[...,None]*trans).sum(-2)+fired[...,None]*reset
    fired=(live*hit).sum(-1)
    a=(1+sig[...,None])/2
    e=(nxt*(equity[0]+a*(equity[1]-equity[0]))).sum(-1)
    p=(nxt*(risk[0]+a*(risk[1]-risk[0]))).sum(-1)
    assert np.max(np.abs(nxt.sum(-1)+fired-1))<2e-11
    return (nxt,mark,fired,e,p),sig

def reset(batch,c):
    g=c[4];e=c[5];p=c[6]
    mass=np.broadcast_to(g,(batch,6,len(g))).copy();w=np.zeros((batch,6))
    return mass,w,w.copy(),np.full_like(w,g@e.mean(0)),np.full_like(w,g@p.mean(0))

def one(xs,cells,channel=None,intervention_step=0):
    s=[reset(len(xs),c) for c in cells]
    last=[]; first=[]; flows=[]; val=[]; diff=0.
    for t,frame in enumerate(xs.transpose(1,0,2)):
        if channel and t==intervention_step:
            s[0]=tuple(x+5 if i==channel else x for i,x in enumerate(s[0]))
        s0,u=step(frame,cells[0],s[0]);s1,v=step(s0[1],cells[1],s[1])
        if channel is None:
            slopes=[study.GAIN*(1-y*y)/(1+study.GAIN*y) for y in (u,v)]
            j=(slopes[1][...,None]*cells[1][7])@(slopes[0][...,None]*cells[0][7])
            a=np.linalg.svd(j,compute_uv=False)
            val.append(a)
            # Central difference of the actual full two step implementations, with both carried states fixed.
            n=4;d=np.cos(np.arange(13)+t)/np.sqrt(13);eps=1e-5
            prev=[tuple(x[:n] for x in row) for row in s]
            marks=[]
            for sign in (-1,1):
                l,_=step(frame[:n]+sign*eps*d,cells[0],prev[0])
                r,_=step(l[1],cells[1],prev[1]);marks.append(r[1])
            diff=max(diff,float(np.max(abs((marks[1]-marks[0])/(2*eps)-j[:n]@d))))
        first.append(s0[1]);flows.append(s0[2]);last.append(s1[1]);s=[s0,s1]
    return np.stack(first),np.stack(flows),np.stack(last),np.array(val),diff

def main(args):
    _,xs=study.speech(args.corpus)
    gain=study.GAIN
    maxslope=2*gain/(1+np.sqrt(1-gain**2))
    results={'closed_form_max_slope':float(maxslope),'reciprocal':float(1/maxslope),'seeds':{}}
    for seed in study.SEEDS:
        parent=args.parents/f'hcsn-uci-speech-{seed}/speech-result/original.pt'
        cells,_,_=study.read_weights(parent,seed)
        a,f,w,s,err=one(xs,cells)
        variant={}
        for i,n in [(3,'equity'),(4,'risk')]:
            a2,f2,w2,_,_=one(xs,cells,i)
            variant[n]={k:np.max(abs(u-v),axis=(1,2)).tolist() for k,u,v in [('lower_wall',a,a2),('lower_fire',f,f2),('upper_wall',w,w2)]}
        later={}
        for i,n in [(3,'equity'),(4,'risk')]:
            a2,f2,w2,_,_=one(xs,cells,i,3)
            later[n]={k:np.max(abs(u-v),axis=(1,2)).tolist() for k,u,v in [('lower_wall',a,a2),('lower_fire',f,f2),('upper_wall',w,w2)]}
            assert later[n]['upper_wall'][:4]==[0.]*4 and later[n]['upper_wall'][4]>0
        bound=maxslope**2*np.linalg.norm(cells[0][7],2)*np.linalg.norm(cells[1][7],2)
        assert s[...,0].max()<=bound+1e-12 and err<1e-8
        assert variant['risk']['upper_wall'][0]==0 and variant['risk']['upper_wall'][1]>1e-6
        # At reset the centroid equals the reset margin, up to FP32 archive roundoff.
        results['seeds'][seed]={'finite_diff_abs_max':err,'operator_upper_bound':float(bound),
           'singular_median':np.median(s,axis=(0,1)).tolist(),'spectral_range':[float(s[...,0].min()),float(s[...,0].max())],
           'sv6_range':[float(s[...,-1].min()),float(s[...,-1].max())],'price_intervention':variant,'nonreset_price_intervention':later}
    args.out.write_text(json.dumps(results,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for n in ('corpus','parents','out'):p.add_argument('--'+n,required=True,type=Path)
    main(p.parse_args())
