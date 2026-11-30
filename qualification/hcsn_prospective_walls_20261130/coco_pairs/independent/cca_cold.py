"""Cold train/dev, write an actual CCA projection, then replay its complete held panel."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
from scipy.linalg import cholesky,solve_triangular,svd
from rank_reference import independent_scores

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text())
def dump(p,r):p.write_text(json.dumps(r,indent=2)+'\n')

def bag(tokens,vocab):
    data=np.zeros((len(tokens),vocab+2))
    row,col=np.nonzero(tokens);np.add.at(data,(row,tokens[row,col]),1.)
    data/=np.maximum(data.sum(1,keepdims=True),1.)
    return data

def project(x,mu,w):
    h=(x-mu)@w
    return h/np.maximum(np.linalg.norm(h,axis=1,keepdims=True),1e-12)

def fit(a,work):
    v=read(a.source/'source.json')['vocab'];p=work/'train_dev.npz';bind=read(work/'train_dev_binding.json')
    assert sha(p)==bind['train_dev_sha256']
    with np.load(p) as d:
        own=d['owners'];assert len(d['images'])==2304 and own.min()==0 and own.max()==2303
        pixels=d['images'].reshape(2304,-1).astype(float)
        words=bag(d['captions'],v)
    tr=own<2048;a0=pixels[own[tr]];b0=words[tr];m0=a0.mean(0);m1=b0.mean(0)
    a0-=m0;b0-=m1;n=len(a0);t=time.perf_counter()
    aa=a0.T@a0/n;bb=b0.T@b0/n;ab=a0.T@b0/n
    aa.flat[::len(aa)+1]+=.1;bb.flat[::len(bb)+1]+=.1
    la=cholesky(aa,lower=True);lb=cholesky(bb,lower=True)
    k=solve_triangular(la,ab,lower=True);k=solve_triangular(lb,k.T,lower=True).T
    u,s,vh=svd(k,full_matrices=False,lapack_driver='gesdd')
    wi=solve_triangular(la.T,u[:,:32]);wt=solve_triangular(lb.T,vh[:32].T)
    linalg=time.perf_counter()-t
    just=own>=2048;zz=project(pixels[2048:],m0,wi);yy=project(words[just],m1,wt)
    re,_=independent_scores(zz,yy,own[just]-2048)
    file=a.out/f'weights-{a.rep}.npz';np.savez_compressed(file,image_mean=m0,text_mean=m1,image_projection=wi,text_projection=wt,correlations=s[:32])
    record=dict(train_dev_sha256=sha(p),train_image_caption_pairs=n,dimensions=[wi.shape[0],wt.shape[0]],rank=32,ridge=.1,
                linear_algebra_seconds=linalg,dev={k:q.tolist() for k,q in re.items()},weights_sha256=sha(file))
    dump(a.out/f'fit-{a.rep}.json',record)

def score(a,work):
    dfile=a.out/'weights-0.npz';seal=read(a.out/'seal.json')
    assert sha(dfile)==seal[0]['weights_sha256']
    with np.load(dfile) as w:par=dict(w)
    datafile=work/'cohort.npz'
    assert sha(datafile)==read(work/'train_dev_binding.json')['cohort_sha256']
    with np.load(datafile) as z:
        own=z['owners'];ix=own>=2304;im=z['images'][2304:].reshape(512,-1).astype(float)
        txt=bag(z['captions'][ix],read(a.source/'source.json')['vocab'])
    result,clusters=independent_scores(project(im,par['image_mean'],par['image_projection']),
        project(txt,par['text_mean'],par['text_projection']),own[ix]-2304)
    baseline=read(a.source/'results.json')['cca']['held']
    e=max(float(abs(vals-baseline[k]).max()) for k,vals in result.items())
    with np.load(a.source/'held_per_image.npz') as raw:per=float(abs(raw['cca']-clusters).max())
    assert e<1e-12 and per<1e-12
    dump(a.out/'score.json',dict(held={k:v.tolist() for k,v in result.items()},population=[512,int(ix.sum())],
        scalar_replay_error=e,per_gallery_item_replay_error=per))

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--mode',default='run');p.add_argument('--rep',type=int,default=0);a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    if a.mode=='run':
        common=[sys.executable,__file__,'--source',str(a.source),'--out',str(a.out)]
        dev=read(a.source/'results.json')['cca']['dev'];rows=[]
        for r in range(3):
            t=time.perf_counter();subprocess.run(common+['--mode','fit','--rep',str(r)],check=True);sec=time.perf_counter()-t
            f=read(a.out/f'fit-{r}.json');err=max(float(abs(np.array(v)-dev[k]).max()) for k,v in f['dev'].items())
            assert err<1e-12;rows.append(dict(rep=r,fit_dev_and_weight_write_cold_process_seconds=sec,dev_replay_error=err,
                weights_sha256=f['weights_sha256'],linear_algebra_seconds=f['linear_algebra_seconds']))
        with np.load(a.out/'weights-0.npz') as z:pars=dict(z)
        for i in (1,2):
            with np.load(a.out/f'weights-{i}.npz') as z:assert all(np.array_equal(pars[k],z[k]) for k in pars)
        dump(a.out/'seal.json',rows);t=time.perf_counter()
        subprocess.run(common+['--mode','score'],check=True);sec=time.perf_counter()-t
        outcome=read(a.out/'score.json');outcome['fresh_held_process_seconds']=sec;dump(a.out/'score.json',outcome)
    elif a.mode=='fit':fit(a,a.source/'working')
    elif a.mode=='score':score(a,a.source/'working')
    else:raise ValueError(a.mode)
if __name__=='__main__':main()
