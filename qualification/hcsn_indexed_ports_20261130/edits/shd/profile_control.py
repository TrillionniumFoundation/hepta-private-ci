"""Reverse-mode optimization of the actual profiled ridge objective with training-only Armijo descent."""
import argparse
import io
import json
from pathlib import Path
from time import perf_counter
from zipfile import ZipFile,ZIP_DEFLATED
import numpy as np
import torch
from tangent import fit_head,features,save_state
from forward_sensitivity import gradient,subject_panel,raw_control
from tangent_followup import reverse_gradient,lbfgs,loss,score_methods


def run(root,bankpath,arm,method="reverse",speaker=None,outdir=None):
    torch.set_num_threads(1)
    t=perf_counter();x,test,y,yt,sp,bank,table,obs,mix=subject_panel(root,bankpath,arm,speaker);panel=perf_counter()-t
    t=perf_counter();f=features(x,mix,table,obs);mu=f.mean(0);sd=np.maximum(f.std(0),1e-5)
    w,b=fit_head(f,y,mu,sd);fit=perf_counter()-t
    oldg=None;oldmix=None;pairs=[];hist=[];rows={};pred={'truth':yt,'speaker':sp};weights={}
    for i in range(9):
        if i in (0,1,2,4,8):
            ft=features(test,mix,table,obs)
            if speaker is None:a,r,o=score_methods(f,ft,mu,sd,w,b,y,yt,sp)
            else:
                from generative import suff,covariance,scorers
                xx=(f-mu)/sd;tt=(ft-mu)/sd;M,N,S=suff(xx,y.argmax(1),range(20))
                r=(tt@w+b).argmax(1);o=scorers(M,N,covariance(S,N.sum()),tt)['lda'].argmax(1)
                a={'ridge':{'held':float(np.mean(r==yt))},'oas':{'held':float(np.mean(o==yt))}}
            rows[i]={**a,'fit_seconds':fit,'training_objective':loss(f,mu,sd,w,b,y)}
            pred[str(i)+'_ridge']=r.astype('u1');pred[str(i)+'_oas']=o.astype('u1')
            save_state(weights,str(i),mix=mix,w=w,b=b,mu=mu,sd=sd)
        if i==8:break
        start=perf_counter()
        if method=='forward':g=gradient(x,y,mix,table,obs,mu,sd,w,b,f).ravel()
        else:g=reverse_gradient(x,y,mix,table,obs,mu,sd,w,b).ravel()
        gradient_seconds=perf_counter()-start
        sy=None
        if oldg is not None:
            step=(mix-oldmix).ravel();dg=g-oldg;sy=float(step@dg)
            if sy>1e-12:pairs.append((step.copy(),dg.copy(),1/sy));pairs=pairs[-4:]
        d=lbfgs(g,pairs)
        if d@g>=0:d=-g
        if not pairs:d=.5*d/np.linalg.norm(d)
        else:d*=min(1.,.5/np.linalg.norm(d))
        der=float(d@g);d=d.reshape(mix.shape);base=loss(f,mu,sd,w,b,y)
        oldg=g.copy();oldmix=mix.copy()
        for frac in [2.**-k for k in range(8)]+[0.]:
            if frac:
                mm=mix+frac*d;ff=features(x,mm,table,obs);ww,bb=fit_head(ff,y,mu,sd)
                val=loss(ff,mu,sd,ww,bb,y)
                if val>base+.0001*frac*der:continue
            else:mm=mix;ff=f;ww=w;bb=b;val=base
            break
        mix,f,w,b=mm,ff,ww,bb;fit+=perf_counter()-start
        hist.append({'iteration':i+1,'curvature':sy,'secant_pairs':len(pairs),'fraction':frac,'objective':val,
                     'gradient_seconds':gradient_seconds,'drive_step':float(frac*np.linalg.norm(d))})
    name='tplus_'+arm+'_profile' if method=='reverse' and speaker is None and outdir is None else f'tprof_{arm}_{method}_{str(speaker) if speaker is not None else "official"}'
    if speaker is not None:
        raw=raw_control(root,speaker).astype('u1');pred['raw_oas']=raw
        for a in rows.values():a['raw_oas']={'held':float(np.mean(raw==yt))}
    if outdir is not None:root=outdir
    (root/(name+'.json')).write_text(json.dumps({'rows':rows,'history':hist,'panel_seconds':panel,'method':method,'held_speaker':speaker,'number_held':len(yt)},indent=2)+'\n')
    np.savez_compressed(root/(name+'_pred.npz'),**pred)
    with ZipFile(root/(name+'_weights.zip'),'w',ZIP_DEFLATED) as z:
        for k,v in weights.items():z.writestr(k,v)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',type=Path);a.add_argument('bank',type=Path);a.add_argument('arm');a.add_argument('--method',default='reverse',choices=('forward','reverse'));a.add_argument('--speaker',type=int);a.add_argument('--outdir',type=Path)
    q=a.parse_args();run(q.root,q.bank,q.arm,q.method,q.speaker,q.outdir)
