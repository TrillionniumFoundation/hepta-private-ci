"""Verify source photo/title identities, group duplicate products, compute fixed visual descriptors."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from time import perf_counter
import unicodedata
import numpy as np
from PIL import Image
from scipy.fft import dctn

COMMIT='0ce98ce4412b0c7b6b76d8fe809c1e78c7e16b5f'
N=1600


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def key(s):
    return ' '.join(re.findall(r'[a-z0-9]+',unicodedata.normalize('NFKD',s.lower())))


def image_features(im):
    rgb=np.asarray(im.resize((48,48),Image.Resampling.BILINEAR),dtype=float)/255.
    low=rgb.reshape(8,6,8,6,3).mean(axis=(1,3)).ravel()
    gray=rgb @ np.array([.299,.587,.114])
    dy,dx=np.gradient(gray)
    mag=np.hypot(dx,dy)
    orient=np.floor(np.mod(np.arctan2(dy,dx),np.pi)*8/np.pi).astype(int)
    tiles=np.arange(36).reshape(6,6).repeat(8,0).repeat(8,1)
    hog=np.bincount((tiles*8+orient).ravel(),weights=mag.ravel(),minlength=36*8).reshape(36,8)
    hog/=np.maximum(.1,np.linalg.norm(hog,axis=1,keepdims=True))
    quadr=np.arange(4).reshape(2,2).repeat(24,0).repeat(24,1)
    bins=np.minimum((8*rgb).astype(int),7)
    hist=np.concatenate([np.bincount((quadr*8+bins[:,:,j]).ravel(),minlength=32)/576. for j in range(3)])
    return np.r_[low,hog.ravel(),np.sqrt(hist)]


def phash(im):
    gray=np.array(im.convert('L').resize((32,32),Image.Resampling.LANCZOS),dtype=float)
    low=dctn(gray,norm='ortho')[:8,:8].ravel()
    bits=low>np.median(low[1:])
    return int.from_bytes(np.packbits(bits).tobytes(),'big')


class Union:
    def __init__(self,n):
        self.p=np.arange(n)
    def root(self,i):
        while self.p[i]!=i:
            self.p[i]=self.p[self.p[i]]
            i=self.p[i]
        return int(i)
    def join(self,i,j):
        a,b=self.root(i),self.root(j)
        self.p[max(a,b)]=min(a,b)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--limit',type=int,default=N)
    a=p.parse_args(); out=a.out;out.mkdir(parents=True,exist_ok=True)
    def git(*cmd):
        return subprocess.check_output(['git','-C',str(a.repo),*cmd])
    assert git('rev-parse','HEAD').decode().strip()==COMMIT
    blob=git('show','HEAD:data/products.json')
    catalog=json.loads(blob)
    tree={}
    for row in git('ls-tree','-r','HEAD','thumbnails').decode().splitlines():
        obj,path=row.split('\t',1);tree[path]=obj.split()[2]
    eligible=[p for p in catalog if p['title'].strip() and 'thumbnails/'+p['handle']+'.jpg' in tree]
    selected=sorted(eligible,key=lambda p:digest(p['handle']))[:a.limit]
    count=len(selected)
    uu=Union(count); hashes=[]; manifest=[]; feats=[]; time_s=[];keys=[{} for _ in range(3)]
    reasons={'title':0,'family':0,'pixel':0,'perceptual':0}
    for i,prod in enumerate(selected):
        start=perf_counter()
        handle=prod['handle'];filename='thumbnails/'+handle+'.jpg';path=a.repo/filename
        src=path.read_bytes() if path.exists() else git('show','HEAD:'+filename)
        git_sha=hashlib.sha1(b'blob '+str(len(src)).encode()+b'\x00'+src).hexdigest()
        assert git_sha==tree[filename]
        import io
        with Image.open(io.BytesIO(src)) as image:
            im=image.convert('RGB')
            decode_digest=hashlib.sha256(str(im.size).encode()+b'\x00'+im.tobytes()).hexdigest()
            ph=phash(im)
            feats.append(image_features(im))
        time_s.append(perf_counter()-start)
        vals=[key(prod['title']),re.sub(r'-[0-9]+$','',handle),decode_digest]
        for name,keymap,s in zip(('title','family','pixel'),keys,vals):
            if s in keymap:
                reasons[name]+=1;uu.join(i,keymap[s])
            else:
                keymap[s]=i
        for j,h in enumerate(hashes):
            if (h^ph).bit_count()<=4:
                reasons['perceptual']+=1;uu.join(i,j)
        hashes.append(ph)
        cat=(prod.get('category') or {}).get('name') or prod.get('product_type') or ''
        manifest.append(dict(handle=handle,title=prod['title'],category=cat,git_blob=git_sha,
                             raw_sha256=hashlib.sha256(src).hexdigest(),pixel_sha256=decode_digest,phash=f'{ph:016x}'))
    reps=[i for i in range(count) if uu.root(i)==i]
    reps.sort(key=lambda i:digest('livostyle-hcsn-split-v1:'+manifest[i]['handle']))
    a1=int(.70*len(reps));a2=a1+int(.15*len(reps))
    assign={i:('train' if j<a1 else 'dev' if j<a2 else 'test') for j,i in enumerate(reps)}
    for i,entry in enumerate(manifest):
        r=uu.root(i)
        entry.update(group=manifest[r]['handle'],representative=(i==r),split=assign[r])
    assert len({key(manifest[i]['title']) for i in reps})==len(reps)
    assert len({manifest[i]['git_blob'] for i in reps})==len(reps)
    feature=np.array([feats[i] for i in reps])
    elapsed=np.array([time_s[i] for i in reps])
    np.savez_compressed(out/'descriptors.npz',x=feature,times=elapsed)
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,separators=(',',':'))+'\n')
    info=dict(source=COMMIT,catalog_sha256=hashlib.sha256(blob).hexdigest(),eligible=len(eligible),
              selected=len(selected),unique_products=len(reps),direct_match_counts=reasons,
              split_counts=[a1,a2-a1,len(reps)-a2],image_dim=feature.shape[1],
              representatives=[manifest[i]['handle'] for i in reps],
              decode_descriptor_s_by_split=[float(t.sum()) for t in np.split(elapsed,[a1,a2])],
              descriptor_sha256=hashlib.sha256(feature.astype('<f8').tobytes()).hexdigest())
    (out/'inputs.json').write_text(json.dumps(info,indent=2)+'\n')
    print({k:v for k,v in info.items() if k!='representatives'})


if __name__=='__main__':
    main()
