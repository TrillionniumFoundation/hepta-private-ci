"""Independently sorted multiple-positive retrieval with a hypergeometric tie adjustment."""
import math
import numpy as np

def independent_scores(images,captions,own):
    sim=images@captions.T
    assert np.isfinite(sim).all()
    n,m=sim.shape
    im=np.zeros((n,3));text=np.zeros((m,3))
    rks=(1,5,10)
    for i,q in enumerate(sim):
        pos=q[own==i];level=pos.max();ordered=np.sort(q)
        lo,hi=np.searchsorted(ordered,level,'left'),np.searchsorted(ordered,level,'right')
        greater=m-hi;equal=hi-lo;good=int(np.count_nonzero(pos==level))
        for j,k in enumerate(rks):
            draws=max(0,min(equal,k-greater))
            im[i,j]=1.-(math.comb(equal-good,draws)/math.comb(equal,draws) if equal-good>=draws else 0.)
    for i,q in enumerate(sim.T):
        target=q[own[i]];ordered=np.sort(q);lo=np.searchsorted(ordered,target,'left');hi=np.searchsorted(ordered,target,'right')
        text[i]=[max(0,min(hi-lo,k-n+hi))/(hi-lo) for k in rks]
    ti=np.stack([text[own==i].mean(0) for i in range(n)])
    report=dict(image_to_text=im.mean(0),text_to_image=ti.mean(0),text_to_image_caption_weighted=text.mean(0),mean=(im.mean(0)+ti.mean(0))/2)
    return report,(im+ti)/2

