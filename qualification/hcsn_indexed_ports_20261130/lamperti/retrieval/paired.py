"""Equal-width paired retrieval with true full-rollover or matched Brownian boundary ports."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import time
import zipfile

import numpy as np
from scipy.integrate import cumulative_simpson
from scipy.interpolate import CubicHermiteSpline,PchipInterpolator
from scipy.special import ndtr


TRAIN=6000
VALID=1000
DIM=32
KS=(1,5,10)


def lexical(names,source):
    raw=zipfile.ZipFile(source).read('Flickr8k.token.txt')
    texts={}
    for line in raw.decode('utf-8',errors='replace').splitlines():
        token,sep,caption=line.partition('\t')
        if not sep:continue
        filename,idx=token.rsplit('#',1)
        texts[(filename,int(idx))]=caption
    files=Path(names).read_text().splitlines()
    assert len(files)==8000 and len(set(files))==8000
    x=np.zeros((40000,512),dtype=np.float32);cache={}
    for j,name in enumerate(files):
        for k in range(5):
            sentence=texts[(name,k)]
            for word in re.findall(r"[a-z0-9]+(?:'[a-z]+)?",sentence.lower()):
                if word not in cache:cache[word]=int.from_bytes(hashlib.blake2b(word.encode(),digest_size=8).digest(),'little')%512
                x[5*j+k,cache[word]]+=1
    idf=np.log((1+5*TRAIN)/(1+np.count_nonzero(x[:5*TRAIN],axis=0)))+1.
    return (np.log1p(x)*idf).astype(np.float64)


def center(a,n):
    return (a-a[:n].mean(0))/np.maximum(a[:n].std(0),1.e-7)


def invroot(c):
    val,vec=np.linalg.eigh(c)
    return (vec/np.sqrt(np.maximum(val,0)+.10))@vec.T


def cca(image,text):
    img=center(image,TRAIN);txt=center(text,5*TRAIN)
    it=img[:TRAIN];tt=txt[:5*TRAIN]
    a=invroot(it.T@it/TRAIN);b=invroot(tt.T@tt/(5*TRAIN))
    cross=it.T@tt.reshape(TRAIN,5,-1).mean(1)/TRAIN
    u,s,v=np.linalg.svd(a@cross@b,full_matrices=False)
    im=img@(a@u[:,:DIM]);te=txt@(b@v[:DIM].T)
    return im,te,s[:DIM]


class Boundary:
    def __init__(self,table):
        grid=np.linspace(0,2,8193)
        e=CubicHermiteSpline(table['knots'],table['equity'],table['slope'])(grid)
        p=(1+grid)**(-table['gamma'])/table['gamma']
        variance=.22**2+4*(.025*e+.018*p)
        self.z=PchipInterpolator(grid,cumulative_simpson(1/np.sqrt(variance),x=grid,initial=0.))
        self.constant=.38/self.z(.38)

    @staticmethod
    def hit(z,t):
        mu=-.25;s=np.sqrt(t)
        return ndtr((-z-mu*t)/s)+np.exp(-2*mu*z)*ndtr((mu*t-z)/s)

    def transform(self,a,name,scale):
        if name=='identity':return a
        if name=='tanh':return np.tanh(scale*a)
        distance=self.z if name=='finance' else lambda x:x/self.constant
        x1=.38+.24*np.tanh(scale*a)
        f1=self.hit(distance(x1),1.)
        logwall=.35*(f1-.5)
        x2=1.38*np.exp(-logwall)-1.
        return self.hit(distance(x2)+distance(.20),.92)


def norm(x):
    return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1.e-14)


def ranks(a,b):
    sim=(norm(a)@norm(b).T).astype(np.float64)
    n=len(a);owner=np.arange(len(b))//5
    assert len(b)==n*5
    target_image=np.array([max(sim[i,5*i:5*i+5]) for i in range(n)])
    target_text=sim[owner,np.arange(len(b))]
    greater_image=(sim>target_image[:,None]).sum(1);equal_image=(sim==target_image[:,None]).sum(1)
    positive_image=np.array([np.sum(sim[i,5*i:5*i+5]==target_image[i]) for i in range(n)])
    greater_text=(sim>target_text).sum(0);equal_text=(sim==target_text).sum(0)
    scores=[];aggregate={}
    for k in KS:
        draw=np.clip(k-greater_image,0,equal_image);not_hit=np.ones(n)
        for j in range(k):
            active=j<draw
            not_hit[active]*=np.maximum(0,equal_image[active]-positive_image[active]-j)/(equal_image[active]-j)
        img=1-not_hit
        cap=np.clip((k-greater_text)/equal_text,0,1).reshape(n,5).mean(1)
        scores.append(.5*(img+cap))
        aggregate[str(k)]=dict(image_to_text=float(img.mean()),text_to_image=float(cap.mean()),
                               mean=float(.5*(img.mean()+cap.mean())))
    return aggregate,np.stack(scores,axis=1)


def representation(image,text,cell,name,scale,head):
    vi=cell.transform(image,name,scale);vt=cell.transform(text,name,scale)
    if head=='refit':
        vi,vt,_=cca(vi,vt)
    else:vi,vt=center(vi,TRAIN),center(vt,5*TRAIN)
    return vi,vt


def stage(frame_path,table_path,out,mode,stage_name,names=None,words=None):
    start=time.perf_counter()
    raw=np.load(frame_path)
    image=raw['image'].reshape(8000,-1).astype(np.float64)
    if mode=='lexical':
        text=lexical(names,words)
    else:
        mask=raw['text_mask'].astype(bool)
        seq=np.where(mask[:,:,None],raw['text'],0.)
        text=np.c_[seq.reshape(40000,-1),mask].astype(np.float64)
    prep=time.perf_counter()-start
    start=time.perf_counter();im,te,spectrum=cca(image,text)
    im,te=center(im,TRAIN),center(te,5*TRAIN)
    latent=time.perf_counter()-start
    cell=Boundary(json.loads(Path(table_path).read_text()))
    out=Path(out);out.mkdir(exist_ok=True)
    if stage_name=='fit':
        options={}
        for name in ['identity','tanh','finance','brownian']:
            rows=[]
            for scale in ([1.] if name=='identity' else [.5,1.,2.]):
                for head in ['direct','refit']:
                    tim=time.perf_counter()
                    vi,vt=representation(im,te,cell,name,scale,head)
                    duration=time.perf_counter()-tim
                    result,_=ranks(vi[TRAIN:TRAIN+VALID],vt[5*TRAIN:5*(TRAIN+VALID)])
                    rows.append(dict(scale=scale,head=head,validation=result,encode_and_fit_s=duration))
            best=max(range(len(rows)),key=lambda j:rows[j]['validation']['5']['mean'])
            options[name]=dict(all=rows,selected=rows[best])
        receipt=dict(mode=mode,prep_seconds=prep,base_cca_seconds=latent,options=options,
                     source_frame_sha256=hashlib.sha256(Path(frame_path).read_bytes()).hexdigest(),
                     split=dict(train=6000,valid=1000,test=1000),canonical_correlations=spectrum.tolist())
        (out/'selection.json').write_text(json.dumps(receipt,indent=2)+'\n')
        print('FIT',mode,{k:v['selected']['validation']['5']['mean'] for k,v in options.items()},flush=True)
        return
    seal=json.loads((out/'selection.json').read_text())
    assert seal['mode']==mode and seal['source_frame_sha256']==hashlib.sha256(Path(frame_path).read_bytes()).hexdigest()
    outputs={};by_image={}
    for name,setting in seal['options'].items():
        chosen=setting['selected']
        tim=time.perf_counter();vi,vt=representation(im,te,cell,name,chosen['scale'],chosen['head'])
        duration=time.perf_counter()-tim
        score,per=ranks(vi[TRAIN+VALID:],vt[5*(TRAIN+VALID):])
        outputs[name]={'scores':score,'selection':[chosen['scale'],chosen['head']],'encode_and_fit_s':duration}
        by_image[name]=per
    rng=np.random.default_rng(81306);indices=rng.integers(0,1000,size=(5000,1000))
    for name in outputs:
        delta=by_image['finance'][:,1]-by_image[name][:,1]
        outputs[name]['finance_minus_this_r5']=float(delta.mean())
        outputs[name]['paired_95']=np.quantile(delta[indices].mean(1),[.025,.975]).tolist()
    np.savez_compressed(out/'test_per_image.npz',**by_image)
    rec={'mode':mode,'source_frame_sha256':seal['source_frame_sha256'],'selection_sha256':hashlib.sha256((out/'selection.json').read_bytes()).hexdigest(),
         'prep_seconds':prep,'base_cca_seconds':latent,'models':outputs}
    (out/'test.json').write_text(json.dumps(rec,indent=2)+'\n')
    print('TEST',mode,{k:v['scores']['5']['mean'] for k,v in outputs.items()},flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('frames',type=Path);p.add_argument('price_table',type=Path);p.add_argument('output',type=Path)
    p.add_argument('mode',choices=['structural','lexical']);p.add_argument('stage',choices=['fit','test'])
    p.add_argument('--names',type=Path);p.add_argument('--caption-zip',type=Path)
    args=p.parse_args();stage(args.frames,args.price_table,args.output,args.mode,args.stage,args.names,args.caption_zip)
