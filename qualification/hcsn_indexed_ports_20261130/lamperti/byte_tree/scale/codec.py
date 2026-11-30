"""Evaluate boundary codebooks and the exact Fisher-angle KL guarantee on full saved models."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
from scipy.special import rel_entr
from scale import binary_decode,model,Port,save,sha


def children(p):
    mass=np.empty((len(p),512));mass[:,256:]=p
    for d in range(7,-1,-1):
        k=2**d;mass[:,k:2*k]=mass[:,2*k:4*k:2]+mass[:,2*k+1:4*k:2]
    return mass[:,2:512:2],mass[:,3:512:2],mass[:,1:256]


def compare(out,prices,seed):
    start=time.perf_counter();prefix=out/str(seed)
    dev=json.loads(prefix.with_suffix('.dev.json').read_bytes());sel=dev['selected']
    src=np.load(prefix.with_suffix('.npz'));n=len(src['keys'])
    c=np.zeros(256*n,dtype='<u4');c[src['indices']]=src['counts']
    p=model(c.reshape(n,256),src['levels'],src['parents'],sel['smoothing'],sel['strength'])
    ix=np.fromfile(out/(str(seed)+'.test.index'),dtype='<u4')
    y=np.fromfile(out/'test.bin',dtype='u1')[1:1+len(ix)]
    sort=np.argsort(ix,kind='stable')
    boundaries=np.searchsorted(ix[sort],np.arange(0,n+512,512))
    port=Port(json.loads(prices.read_bytes()));codec={}
    for b in (6,8,12):
        centers=(np.arange(2**b)+.5)*np.pi/(2*2**b)
        bwall=port.walls(np.sin(centers)**2)
        codec[str(b)]=port.prob(bwall)
    variants=['rare-side-f64','6','8','12'];loss={k:np.zeros(len(ix)) for k in variants}
    klmax=dict.fromkeys(variants,0.);norm=dict.fromkeys(variants,0.)
    dmax=dict.fromkeys(variants,0.);weighted=dict.fromkeys(variants,0.)
    visits=np.bincount(ix,minlength=n).astype(float)/len(ix)
    flipped=0;minprob=1.;max_code_reconstruction=0.
    for j in (6,8,12):
        expected=np.sin((np.arange(2**j)+.5)*np.pi/(2*2**j))**2
        max_code_reconstruction=max(max_code_reconstruction,float(abs(codec[str(j)]-expected).max()))
    for block,i in enumerate(range(0,n,512)):
        ps=p[i:i+512];left,right,parent=children(ps)
        flip=left>right;flipped+=int(flip.sum());rare=np.minimum(left,right)/parent
        minprob=min(minprob,float(rare.min()))
        qleft=left/parent
        pos=sort[boundaries[block]:boundaries[block+1]]
        for key in variants:
            if key=='rare-side-f64':
                rr=port.prob(port.walls(rare))
                # Preserve the small branch directly, with its orientation transmitted separately.
                ql=np.where(flip,1-rr,rr);qr=np.where(flip,rr,1-rr)
                m=np.ones((len(ps),512))
                for d in range(8):
                    a=2**d;v=m[:,a:2*a]
                    m[:,2*a:4*a:2]=v*ql[:,a-1:2*a-1];m[:,2*a+1:4*a:2]=v*qr[:,a-1:2*a-1]
                prob=m[:,256:]
            else:
                bins=2**int(key)
                ids=np.minimum(bins-1,(np.arcsin(np.sqrt(qleft))*(2*bins/np.pi)).astype('i4'))
                prob=binary_decode(codec[key][ids])
            divergence=rel_entr(ps,prob).sum(1)/np.log(2)
            klmax[key]=max(klmax[key],float(divergence.max()))
            weighted[key]+=float(np.dot(visits[i:i+len(ps)],divergence))
            norm[key]=max(norm[key],float(abs(prob.sum(1)-1).max()))
            dmax[key]=max(dmax[key],float(abs(prob-ps).max()))
            loss[key][pos]=-np.log2(prob[ix[pos]-i,y[pos]])
    original=-np.log2(p[ix,y])
    methods={}
    for key in variants:
        bound=None if key=='rare-side-f64' else float(72*np.sin(np.pi/(4*2**int(key)))**2/np.log(2))
        if bound is not None:assert klmax[key]<bound+1e-9
        assert norm[key]<2e-15
        methods[key]=dict(full_test_bpb=float(loss[key].mean()),data_delta_bpb=float((loss[key]-original).mean()),
            maximum_context_KL_bits=klmax[key],test_context_weighted_model_KL_bits=weighted[key],bound_bits=bound,
            max_leaf_error=dmax[key],max_normalization_error=norm[key])
    report=dict(seed=seed,context_count=n,rare_side_orientation_count=flipped,orientation_bits=n*255,
        smallest_rare_branch_probability=minprob,max_codebook_probability_error=max_code_reconstruction,
        seconds=time.perf_counter()-start,methods=methods)
    save(prefix.with_suffix('.codec.json'),report);print(json.dumps(report),flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('out',type=Path);ap.add_argument('prices',type=Path);ap.add_argument('seed',type=int)
    compare(**vars(ap.parse_args()))
