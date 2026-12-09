"""Outward reproduction of each new cluster from its physical arrays and raw decoder outputs."""
from decimal import Decimal as D, Context, ROUND_FLOOR, ROUND_CEILING
from fractions import Fraction as F
from pathlib import Path
from functools import lru_cache
import hashlib,io,json,math,sys,tarfile,time
import torch
import numpy as np


lo=Context(prec=45,rounding=ROUND_FLOOR);hi=Context(prec=45,rounding=ROUND_CEILING)
zero=(D(0),D(0));one=(D(1),D(1))
def rat(f):
    f=F(f);a,b=D(f.numerator),D(f.denominator)
    return (lo.divide(a,b),hi.divide(a,b))
def add(x,y):return lo.add(x[0],y[0]),hi.add(x[1],y[1])
def sub(x,y):return lo.subtract(x[0],y[1]),hi.subtract(x[1],y[0])
def prod(x,y):
    assert min(x[0],y[0])>=0
    return lo.multiply(x[0],y[0]),hi.multiply(x[1],y[1])
def div(x,y):
    assert x[0]>=0 and y[0]>0
    return lo.divide(x[0],y[1]),hi.divide(x[1],y[0])
def plus(seq):
    v=zero
    for x in seq:v=add(v,x)
    return v
def exp(x):
    # Decimal.exp is correctly nearest-rounded; adjacent endpoints cover each input and its rounding.
    return lo.next_minus(lo.exp(x[0])),hi.next_plus(hi.exp(x[1]))
def unit(x):return max(D(0),x[0]),min(D(1),x[1])
def scalar(x):
    v=D.from_float(float(x));return v,v
def soft(z):
    vals=[scalar(x) for x in z];m=max(v[0] for v in vals);ex=[exp(sub(v,(m,m))) for v in vals];den=plus(ex)
    return [unit(div(y,den)) for y in ex]
rates=(F(50),F(50,9),F(1,2))
factors=[[exp(rat(-r*j)) for r in rates] for j in range(3)]
@lru_cache(maxsize=35000)
def kernels(d):
    base=[exp(rat(-r*d)) for r in rates]
    return [div(plus(prod(v,y) for v,y in zip(base,row)),rat(3)) for row in factors]
def K(a,b):
    d=F()
    for k,s in [('image',255),('video',255),('audio',32767)]:
        assert a[k].shape==b[k].shape and a[k].size*(2*s)**2 < 2**63
        v=a[k].astype(np.int64)-b[k].astype(np.int64)
        d+=F(int(np.vdot(v.ravel(),v.ravel())),a[k].size*s*s)
    return kernels(d)
def weighted(x,y,k):
    x,y=unit(x),unit(y);u,v=unit(sub(one,x)),unit(sub(one,y))
    return plus(prod(prod(a,b),c) for a,b,c in [(x,y,k[0]),(x,v,k[1]),(u,y,k[1]),(u,v,k[2])])
def terminal(row,templates,weights):
    a,ps,c=row;cross=[];stopped=[];fee=rat(F(190-c,760))
    for t,w in zip(templates,weights):
        ks=K(a,t);pro=[p[int(j)] for p,j in zip(ps,t['text'])]
        cross.append(prod(w,weighted(*pro,ks)))
        zs=[div(one,add(add(one,v),fee)) for v in ks]
        stopped.append(prod(w,weighted(*pro,zs)))
    return plus(cross),plus(stopped)
def one_arm(samples,target,weights):
    a,p,c=samples[0];b,q,_=samples[1]
    matches=[plus(prod(u,v) for u,v in zip(x,y)) for x,y in zip(p,q)]
    pp=weighted(*matches,K(a,b))
    terms=[terminal(z,target,weights) for z in samples]
    # two independent samples: -2 E pair-to-target is minus the sum
    return sub(pp,add(terms[0][0],terms[1][0])),[v[1] for v in terms]
def G(z,b):return z/(1+b*z)
def T(z,u,b):return G(u,b)+(z-u)/(1+b*u)**2
def anchored(z,anchor,q):
    d,c=[(0,65),(3,140),(3,155)][q//3];b=F(d,16);u=F(anchor)
    lower=div(plus((rat(G(F(v[0]),b))[0],rat(G(F(v[1]),b))[1]) for v in z),rat(2))
    upper=div(plus((rat(T(F(v[0]),u,b))[0],rat(T(F(v[1]),u,b))[1]) for v in z),rat(2))
    return lower,upper
def ranges(q,anchor):
    d,c=[(0,65),(3,140),(3,155)][q//3];b=F(d,16);u=F(anchor);f=F(190-c,760)
    a,a1=1/(2+f),1/(1+f)
    return [G(a,b),G(a1,b),T(a,u,b),T(a1,u,b)]
def error(x,pair):
    f=F(x)
    return max(abs(f-F(v)) for v in pair)
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
from collections import Counter
from PIL import Image
import re,wave
NAMES={'audio':'audio.wav','image':'image.png','video':'video.apng','text':'text.txt'}
def decoded(k,blob):
    if k=='text':
        v=re.fullmatch(rb'action=(0|[1-9][0-9]*);sound=(0|[1-9][0-9]*)\n',blob);assert v
        return np.array([int(q) for q in v.groups()])
    if k=='audio':
        with wave.open(io.BytesIO(blob),'rb') as w:
            assert (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes())==(1,2,2048,1024)
            return np.frombuffer(w.readframes(1024),'<i2')
    with Image.open(io.BytesIO(blob)) as im:
        assert im.format=='PNG' and im.mode=='RGB'
        if k=='image':return np.asarray(im).copy().transpose(2,0,1)
        frames=[]
        for j in range(im.n_frames):
            im.seek(j);n=im.info['duration']/120;assert n==int(n)>0
            frames.extend([np.asarray(im.convert('RGB')).copy().transpose(2,0,1)]*int(n))
        assert len(frames)==4
        return np.stack(frames)
def read(p):return json.loads(p.read_bytes())

from concurrent.futures import ProcessPoolExecutor
from decimal import localcontext
import os
def atom(p,data):
    tmp=p.with_suffix('.partial');tmp.write_text(json.dumps(data,indent=1)+'\n');tmp.replace(p)
def pair(l,r):
    a,p=l;b,q=r
    m=[plus(prod(x,y) for x,y in zip(u,v)) for u,v in zip(p,q)]
    return weighted(*m,K(a,b))
def price(item):
    source,folder,ix=item
    out=folder/f'group-{ix:03d}.json'
    if out.exists():return
    sh=source/f'shard-{ix%4}'
    row=read(sh/f'group-{ix:03d}.json');arc=sh/f'group-{ix:03d}.tar.gz'
    assert digest(arc)==row['archive']['sha256'] and ix==row['index']
    with tarfile.open(arc,'r|gz') as tf:
        stored={};seen=set();members=0;nbytes=0
        for m in tf:
            assert m.isfile() and m.name not in seen
            seen.add(m.name);members+=1;nbytes+=m.size
            if m.name=='SCIENTIFIC.json':
                assert json.load(tf.extractfile(m))=={k:v for k,v in row.items() if k!='archive'}
                continue
            a=m.name.split('/')
            if len(a)<4 or not a[0].startswith('cluster-'):continue
            assert a[1] in ('rep-0','rep-1') and a[2] in ('encoder','original')
            name='/'.join(a[3:])
            if name in ['PATH.json','RAW_DECODER.pt','OBSERVATION.npz',*['media/'+nm for nm in NAMES.values()]]:
                key=(int(a[0].split('-')[1]),int(a[1][-1]),a[2]);stored.setdefault(key,{})[name]=tf.extractfile(m).read()
    n=row['allocation']
    assert (members,nbytes)==(row['archive']['members'],row['archive']['raw_bytes']) and len(stored)==4*n
    scores=[]
    for j in range(n):
        records={}
        for rep in (0,1):
            for pol in ('encoder','original'):
                r=stored.pop((j,rep,pol));p=json.loads(r['PATH.json']);obs={}
                assert hashlib.sha256(r['RAW_DECODER.pt']).hexdigest()==p['decoder']['file_sha256'] and hashlib.sha256(r['OBSERVATION.npz']).hexdigest()==p['observation_npz_sha256']
                with np.load(io.BytesIO(r['OBSERVATION.npz']),allow_pickle=False) as z:
                    for k,name in NAMES.items():
                        raw=r['media/'+name]
                        assert hashlib.sha256(raw).hexdigest()==p['media_sha256'][k];obs[k]=decoded(k,raw);assert np.array_equal(obs[k],z[k])
                t=torch.load(io.BytesIO(r['RAW_DECODER.pt']),map_location='cpu',weights_only=True)['text']
                records[rep,pol]=(obs,[soft(q.numpy().ravel()) for q in t])
        e0,e1=records[0,'encoder'],records[1,'encoder'];b0,b1=records[0,'original'],records[1,'original']
        v=sub(add(pair(e0,e1),pair(b0,b1)),add(pair(e0,b1),pair(b0,e1)))
        assert D(-2)<=v[0]<=v[1]<=D(2);scores.append([str(v[0]),str(v[1])])
    atom(out,{'ix':ix,'count':n,'input_mass':row['weight'],'original_archive':row['archive'],'curvature_interval_per_cluster':scores})
def main(source,out):
    out.mkdir(exist_ok=True)
    ids=sorted(int(z.stem.split('-')[-1]) for z in source.glob('shard-*/group-*.json'));assert len(set(ids))==len(ids)==243
    with ProcessPoolExecutor(max_workers=3) as pool:
        for i,_ in enumerate(pool.map(price,[(source,out,k) for k in ids]),1):
            if i%45==0:print('completed',i,flush=True)
    total=F();up=F();down=F();s2=F();count=0;maxw=F()
    for i in ids:
        z=read(out/f'group-{i:03d}.json');p=F(*map(int,z['input_mass']));n=z['count'];total+=p;alpha=p/n;s2+=n*alpha*alpha;count+=n;maxw=max(maxw,alpha)
        for l,h in z['curvature_interval_per_cluster']:
            down+=alpha*F(l);up+=alpha*F(h)
    assert (total,count)==(F(1719,4000),3186)
    c=Context(prec=75,rounding=ROUND_CEILING);w=c.divide(D(s2.numerator),D(s2.denominator));rad=c.next_plus(c.sqrt(c.multiply(D(8),c.multiply(w,c.next_plus(c.ln(D(100)))))))
    result={'groups':len(ids),'clusters':count,'media_redecoded':16*count,'mass_changed':str(total),'squared_weights':str(s2),'max_weight':str(maxw),'D_estimate_interval':[str(rat(down)[0]),str(rat(up)[1])],'D_one_sided_99_upper':str(c.add(c.divide(D(up.numerator),D(up.denominator)),rad)),'hoeffding_radius_upper':str(rad),'source_archive_count':len(ids)}
    atom(out/'RESULT.json',result)
    p=out/'CURVATURE-3186.tar.xz'
    with tarfile.open(p,'x:xz') as tf:
        for f in sorted(out.glob('*.json')):tf.add(f,f.name,recursive=False)
        tf.add(Path(__file__),'curvature.py',recursive=False)
    print(json.dumps(result),p.stat().st_size,digest(p),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
