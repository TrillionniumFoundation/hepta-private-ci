"""Independent symmetric-whitening CCA reference, using generated image/text pairs."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np

def white(c):
    l,v=np.linalg.eigh(c)
    return (v/np.sqrt(l))@v.T

def solve(a,cap,owner,vocab):
    counts=np.stack([np.bincount(row[row>0],minlength=vocab+2) for row in cap])
    counts=counts/np.maximum(counts.sum(1,keepdims=True),1)
    ix=owner<2048
    a=a-a[owner[ix]].mean(0);counts=counts-counts[ix].mean(0)
    aa,cc=a[owner[ix]],counts[ix];n=len(aa)
    w1=white(aa.T@aa/n+.1*np.eye(a.shape[1]))
    w2=white(cc.T@cc/n+.1*np.eye(cc.shape[1]))
    u,s,vh=np.linalg.svd(w1@(aa.T@cc/n)@w2,full_matrices=False)
    img=a@w1@u[:,:32];txt=counts@w2@vh[:32].T
    return s,img/np.maximum(np.linalg.norm(img,axis=1,keepdims=True),1e-12),txt/np.maximum(np.linalg.norm(txt,axis=1,keepdims=True),1e-12)

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();sys.path.insert(0,str(a.source.resolve()));import fit,score
    rng=np.random.default_rng(36492);vocab=15
    imgs=rng.normal(size=(2816,2,3)).astype(np.float32);own=np.repeat(np.arange(2816),1+np.arange(2816)%3)
    cap=rng.integers(vocab+1,size=(len(own),11));A=imgs.reshape(len(imgs),-1).astype(float)
    actual=score.cca(imgs,cap,own,vocab)
    s,img,txt=solve(A,cap,own,vocab)
    errs=[]
    for k,lo,hi in [('dev',2048,2304),('held',2304,2816)]:
        keep=(own>=lo)&(own<hi);r=fit.scores(img[lo:hi],txt[keep],own[keep]-lo)
        errs.extend(float(abs(np.asarray(r[n])-actual[k][n]).max()) for n in ('mean','per_image','image_to_text','text_to_image'))
    swapped=imgs.copy();swapped[2048:]*=-83
    c2=cap.copy();c2[own>=2048]=1+((c2[own>=2048]+4)%vocab)
    altered=score.cca(swapped,c2,own,vocab)
    exact=np.array_equal(actual['typical_correlations'],altered['typical_correlations'])
    corr_err=float(abs(np.array(actual['typical_correlations'])-s[:32]).max())
    assert exact and corr_err<1e-12 and max(errs)<1e-12
    parent=np.repeat(np.arange(12),1+np.arange(12)%5)
    tied=fit.scores(np.zeros((12,2)),np.zeros((len(parent),2)),parent)
    chance=score.chance(parent)
    chance_error=max(float(abs(np.array(tied[k])-chance[k]).max()) for k in ('mean','text_to_image','image_to_text'))
    assert chance_error<1e-12
    a.out.write_text(json.dumps(dict(source='entirely generated pixels and token IDs, no real cohort',
        train_pairs=int((own<2048).sum()),chosen_dims=img.shape[1],
        max_cholesky_vs_symmetric_whitening_canonical_correlation_error=corr_err,
        max_retrieval_metric_error=max(errs),train_spectrum_invariant_to_entire_nontrain_swap=exact,
        all_tied_unequal_caption_chance_max_error=chance_error),indent=2)+'\n')
if __name__=='__main__':main()
