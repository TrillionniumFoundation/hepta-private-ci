"""Image-only, disjoint-fold verification of release JPEGs against the original compressed image codes."""
import hashlib
import io
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment
from rawscan import acquire,inverse,normalization,sha_file


def features(root,archive,packed,names):
    panels=np.load(packed,allow_pickle=False)
    assert panels['image_codes'].shape==(8000,16)
    code=panels['image_centers'][panels['image_codes']].reshape(8000,-1).astype('f8')
    apertures=[]
    for a in range(0,8000,500):
        m,_=acquire(archive,names[a:a+500]);apertures.append(m[:,0].reshape(len(m),-1))
    return np.concatenate(apertures).astype('f8'),code


def geometry(left,right,tr,tt):
    ax,bx=normalization(left[tr]);ay,by=normalization(right[tr])
    x=(left[tr]-ax)/bx;y=(right[tr]-ay)/by;n=len(x)
    a=inverse(x.T@x/n);b=inverse(y.T@y/n)
    u,s,v=np.linalg.svd(a@(x.T@y/n)@b,full_matrices=False)
    wi=a@u[:,:64];wt=b@v[:64].T
    im,isd=normalization(x@wi);tm,tsd=normalization(y@wt)
    x=(((left[tt]-ax)/bx)@wi-im)/isd;y=(((right[tt]-ay)/by)@wt-tm)/tsd
    return x,y,s[:64]


def details(x,y):
    x=x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-12)
    y=y/np.maximum(np.linalg.norm(y,axis=1,keepdims=True),1e-12)
    score=x@y.T
    targets=np.diag(score)
    rows=np.argmax(score,axis=1);cols=np.argmax(score,axis=0);index=np.arange(len(x))
    ranks=1+(score>targets[:,None]).sum(axis=1)
    reverse_ranks=1+(score>targets[None,:]).sum(axis=0)
    ri,ci=linear_sum_assignment(score,maximize=True);assert np.array_equal(ri,index)
    return np.stack((ranks,reverse_ranks,rows==index,cols==index,(rows==index)&(cols==index),ci==index),axis=1)


def main(archive,packed,namesfile,proof,destination):
    artifact=json.loads(proof.read_bytes())
    assert artifact['test_sha256'] and artifact['test_commit'] and artifact['primary_sealed']
    n=namesfile.read_text().splitlines();assert len(set(n))==8000
    canon=[hashlib.sha256(t.encode()).digest() for t in n]
    fold=np.asarray([int.from_bytes(v,'big')%5 for v in canon],dtype='i1')
    x,y=features(namesfile.parent,archive,packed,n)
    sizes={};by={32:np.empty((8000,6),'i4'),64:np.empty((8000,6),'i4')}
    for j in range(5):
        use=fold!=j;test=~use;xi,yi,cor=geometry(x,y,use,test);sizes[j]=int(test.sum())
        for q in (32,64):
            by[q][test]=details(xi[:,:q],yi[:,:q])
        print('fold',j,sizes[j],by[64][test,2:].sum(0).tolist(),flush=True)
    dest=destination.with_suffix('.npz')
    anonymous_ids=np.frombuffer(b''.join(canon),dtype='u1').reshape(8000,32)
    np.savez_compressed(dest,anonymous_ids=anonymous_ids,fold=fold,dim32=by[32],dim64=by[64])
    summary={}
    for k,data in by.items():
        summary[str(k)]=dict(top1_pixel_to_code=int(data[:,2].sum()),top1_code_to_pixel=int(data[:,3].sum()),
                             mutual_correct=int(data[:,4].sum()),assignment_correct=int(data[:,5].sum()),
                             median_true_rank=float(np.median(data[:,0])),reverse_median_true_rank=float(np.median(data[:,1])),
                             chance_top1_expected=5,fold_top1_counts=[int(data[fold==j,2].sum()) for j in range(5)])
    with destination.open('x') as f:json.dump(dict(original_archive=sha_file(archive),panel=sha_file(packed),source_names=sha_file(namesfile),
               scientific_test=artifact,fold_sizes=sizes,results=summary,
               output_fields=['true_pixel_to_code_rank','true_code_to_pixel_rank','top1_pixel_to_code','top1_code_to_pixel','mutual_top1','correct_assignment'],
               anonymous_output_sha256=sha_file(dest)),f,sort_keys=True,indent=2);f.write('\n')


if __name__=='__main__':main(*(Path(q) for q in sys.argv[1:]))
