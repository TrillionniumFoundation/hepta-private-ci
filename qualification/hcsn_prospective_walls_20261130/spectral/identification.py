"""Demonstrate exact dense reparametrization versus a state-local cost restriction."""
import json
from pathlib import Path
import sys

import numpy as np
import torch
from wall import ProspectiveWall

B=67.44151539
SCALE=.025


def trajectory(inputs,T,W,R,b):
    n=len(inputs);h=np.zeros((n,4));walls=[];costs=[];regs=[];probs=[]
    for t in range(inputs.shape[1]):
        v=inputs[:,t];reg=np.stack([v,h,np.ones_like(h)],-1);c=v@W.T+h@R.T+b;db=c@T.T
        m=np.log1p(db/B);h=(B/SCALE)*m
        regs.append(reg);costs.append(c);walls.append(m);probs.append(.5+.5*np.tanh(h))
    return {k:np.stack(v,1) for k,v in [('reg',regs),('cost',costs),('wall',walls),('prob',probs)]}


def calibrate_local(train,t1):
    target=B*np.expm1(train['wall']).reshape(-1,4)
    regs=train['reg'].reshape(-1,4,3)
    design=np.einsum('kj,njh->nkjh',t1,regs).reshape(-1,12)
    coeff=np.linalg.lstsq(design,target.reshape(-1),rcond=None)[0].reshape(4,3)
    return np.diag(coeff[:,0]),np.diag(coeff[:,1]),coeff[:,2]


def compare(a,b,features):
    diff=a['wall']-b['wall'];pa=np.transpose(a['prob'],(0,2,1));pb=np.transpose(b['prob'],(0,2,1))
    u=np.random.default_rng(11113).random((len(pa),64,4,6));bits=np.left_shift(1,np.arange(6))
    za=((u<pa[:,None])*bits).sum(-1);zb=((u<pb[:,None])*bits).sum(-1)
    return dict(max_logwall=float(abs(diff).max()),rms_asset_wall=float(np.sqrt(np.mean((B*(np.expm1(a['wall'])-np.expm1(b['wall'])))**2))),
                max_q=float(abs(pa-pb).max()),mean_abs_q=float(abs(pa-pb).mean()),fraction_single_24bit_packets_changed=float((za!=zb).any(-1).mean()),
                received_feature_rmse=float(np.mean((features[za]-features[zb])**2)**.5),max_cost=float(abs(b['cost']).max()))


if __name__=='__main__':
    torch.set_num_threads(1);torch.set_default_dtype(torch.float64)
    data=json.loads(Path(sys.argv[1]).read_text());corpus=data['corpora']['JapaneseVowels'];f=np.array(data['features']['physical'])
    x,xt=[np.tanh(np.array(corpus[s]['x'])[:,:,:4]) for s in ('train','test')]
    pi=[.1,.2,.3,.4];edges=[(0,1),(1,2),(2,3)];wall=ProspectiveWall(pi,edges)
    def get(logits):
        with torch.no_grad():
            wall.edge_logits.copy_(torch.tensor(logits));return wall(torch.eye(4)).T.numpy().copy(),wall.cost_for_wall_shift(torch.eye(4)).T.numpy().copy()
    t0,_=get([-1.1,.7,-.3]);t1,i1=get([.9,-.8,1.2]);mapping=i1@t0
    assert np.linalg.norm(t1@mapping-t0,ord=np.inf)<1e-9
    w=np.diag([.007,-.010,.009,.012]);r=np.diag([.001,.002,-.001,.003]);bias=np.array([.0005,-.001,.0003,.0011]);orig=(w,r,bias)
    source=trajectory(x,t0,*orig);ref=trajectory(xt,t0,*orig);constrained=calibrate_local(source,t1)
    cases={'change_only_edges':orig,'dense_compensated':tuple(mapping@a for a in orig),'best_teacher_forced_diagonal':constrained}
    comparisons={k:compare(ref,trajectory(xt,t1,*v),f) for k,v in cases.items()}
    out=dict(inputs=[len(x),len(xt)],input_features=[0,1,2,3],edge_logits=[[-1.1,.7,-.3],[.9,-.8,1.2]],
             max_off_diagonal_compensation=float(abs(mapping-np.diag(np.diag(mapping))).max()),relative_response_operator_change=float(np.linalg.norm(t0-t1)/np.linalg.norm(t0)),
             estimated_original_max_cost=float(max(abs(source['cost']).max(),abs(ref['cost']).max())),comparison=comparisons,dense_map=mapping.tolist())
    assert comparisons['dense_compensated']['max_q']<1e-9 and comparisons['dense_compensated']['fraction_single_24bit_packets_changed']==0
    print(json.dumps(out,indent=2))
