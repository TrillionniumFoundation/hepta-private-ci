"""One joint policy. Pay 16+8+4 actual acoustic forwards; serialize only selected media."""
from pathlib import Path
import time
import wave
import hashlib
import json
import os
import sys
import numpy as np
import torch
from PIL import Image, ImageSequence
from delivery import (nt, integrate, forecast, compress, REQUIRED, TILES, MASK, solve,
                      conditional_choices, late_actions)
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'validation'))
from prepare import recognize,setup,kernel
from prefix import SETS_V7
from tile_policy import sparse_decode

NAMES=('text.txt','audio.wav','image.png','video.apng')


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def write(path,mask,packet):
    path.mkdir(parents=True,exist_ok=False)
    files=[path/f for f in NAMES]
    t,a,i,v=packet
    (files[0]).write_text('color_id='+str(t//4)+' preposition_id='+str(t%4)+'\n')
    if mask&2:
        with wave.open(str(files[1]),'wb') as f:
            f.setparams((1,2,2048,0,'NONE','not compressed'))
            f.writeframes(a.tobytes())
    if mask&4:
        Image.fromarray(i).save(files[2])
    if mask&8:
        frames=[Image.fromarray(x) for x in v]
        frames[0].save(files[3],format='PNG',save_all=True,append_images=frames[1:],duration=120,loop=0)
    present=[files[j] for j in range(4) if mask&(1<<j)]
    assert set(path.iterdir())==set(present)
    nums=[int(word.split('=')[1]) for word in files[0].read_text().split()]
    assert t==4*nums[0]+nums[1]
    if mask&2:
        with wave.open(str(files[1]),'rb') as f:
            assert f.getparams()[:4]==(1,2,2048,1024)
            assert np.array_equal(np.frombuffer(f.readframes(1024),dtype='<i2'),a)
    if mask&4:
        with Image.open(files[2]) as img:
            assert np.array_equal(np.asarray(img),i)
    if mask&8:
        with Image.open(files[3]) as img:
            assert np.array_equal(np.stack([np.asarray(u.convert('RGB')) for u in ImageSequence.Iterator(img)]),v)
    return ''.join(sha(f) for f in present)


def late_inputs(root,rows,f,t,e,asr):
    features=[]
    images=[]
    for j in t:
        r=rows[j]
        file=root/'PACKETS'/r['packet']
        assert sha(file)==r['sha256']
        with np.load(file,allow_pickle=False) as z:
            img=z['public_image']/255.
            features.append(np.concatenate((f[j,:4].numpy(),z['public_audio'].flatten(),
                              img.flatten(),(z['public_video']/255.).flatten())))
            images.append(img)
    return torch.from_numpy(np.stack(features)),torch.from_numpy(np.stack(images)),e[t],asr


def pruned(table):
    from sweep import screen
    from recourse import combos, second_table
    result=screen(table,(0.,.0001,.0003))
    assert result['finished']
    s=np.array(result['S'])
    # The continuation lookup addresses only quartets wholly inside s.
    ids=combos(len(table[0]),4)
    chosen=np.isin(ids,s).all(1)
    buf=np.full((len(ids),16),np.nan)
    buf[chosen]=second_table(table[1][s],table[2][s],table[4][s],772)
    return dict(S=s,T_table=buf)


def panel(root,rows,f,net,pair,law,values,path,seed,fast):
    counts=[]
    tic=time.perf_counter()
    def read(ids,when):
        z=[]
        for j in ids:
            r=rows[j]
            src=root/'originals'/r['speaker']/(r['stem']+'.mpg')
            assert sha(src)==r['original_video_sha256']
            z.append(recognize(*net,src,r,int(f[j,:4].argmax()),when))
        counts.append(len(ids))
        return torch.tensor(np.stack(z))
    e=read(range(16),1.)
    im=f[:,1028:1796].reshape(-1,3,16,16)
    early=pair[0]
    # The original init also runs a 32-row quota head. Only its state is needed.
    z0=early.encode(f)
    state=early.step(z0,torch.zeros_like(z0),torch.zeros_like(z0),e)
    a=early.emit(state,im,e,0)
    h=nt.visible(f,e).numpy()
    legal=MASK[None,:]&REQUIRED[:,None]==REQUIRED[:,None]
    start=time.perf_counter()
    table,policy=compress(forecast(law,h,values),legal)
    sol=pruned(table) if fast else solve(*table)
    planning=time.perf_counter()-start
    s=sol['S']
    mid=read(s,1.25)
    b=(nt.entropy(mid).numpy()>law.cut[0]).astype(int)
    t=conditional_choices(sol['T_table'],16,s,b[None,:])[0][0]
    assert len(set(t))==4 and set(t)<=set(s)
    g=b[np.searchsorted(s,t)]
    z=late_inputs(root,rows,f,t,e,read(t,1.5))
    c=((z[1]-im[t]).flatten(1).abs().mean(1).numpy()>law.cut[1]).astype(int)
    update=late_actions(table[2][t,g,c],772)
    delivery=policy[0].copy()
    delivery[s]=policy[1][s,b]
    delivery[t]=policy[2][t,g,c,update]
    required=MASK[delivery]
    mask=MASK[update]&required[t]
    assert (required&REQUIRED==REQUIRED).all()
    assert counts==[16,8,4] and TILES[mask//2].sum()<=772
    stop=np.flatnonzero(~np.isin(s,t))
    obs=mid[stop]
    u=early.step(*(v[s[stop]] for v in state),obs)[0]
    tau=(np.log(2)*early.temp[1].tanh()).exp()
    a[0][s[stop]]=(obs.clamp_min(1.e-9).log()/tau+.6*early.heads[0](u)).softmax(1)
    for target,v in zip(a,sparse_decode(pair[1],z,tuple(v[t] for v in a),mask),strict=True):
        target[t]=v
    draw=torch.multinomial(a[0],1,generator=torch.Generator().manual_seed(seed))[:,0].tolist()
    wav=(a[1]*32768).round().clamp(-32768,32767).numpy().astype('<i2')
    rgb=lambda x:(255*x).round().byte().movedim(-3,-1).numpy()
    h=hashlib.sha256()
    for j,packet in enumerate(zip(draw,wav,rgb(a[2]),rgb(a[3]),strict=True)):
        h.update(write(path/str(j),int(required[j]),packet).encode())
    report=dict(asr=counts,macs=int(512*(4+TILES[mask//2].sum())),sha=h.hexdigest(),
                files=sum(int(x).bit_count() for x in required),planning=planning,
                seconds=time.perf_counter()-tic,delivered=np.bincount(delivery,minlength=8).tolist())
    return a,delivery,draw,report,(s,t,mask,e,mid,z)


def decide_replay(law,h,values,u,v,decide):
    s,t,d,mask,_=decide(law,h,values,lambda s:u[s],lambda t:v[t])['joint']
    return s,t,d,MASK[mask]


@torch.inference_mode()
def main(root,folder,out,fast=False):
    root,folder,out=root.resolve(),folder.resolve(),out.resolve()
    os.chdir(root)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    net=(*setup(),kernel())
    torch.set_default_dtype(torch.float64)
    out.mkdir(exist_ok=False)
    seed=nt.SEEDS[0]
    pair=nt.read_pair(root,folder,seed)
    x=nt.first(root,folder,'fit')
    pm=nt.mid(root,'fit',range(96))
    z=nt.reveal(root,'fit',range(96))
    raw=nt.score_matrices(pair,x,pm,z,nt.targets(root,'fit'))
    law=nt.Law(nt.features(x,pm,z),raw)
    values=integrate(raw)
    plans=[]
    for key in ('evaluation','external','replica'):
        sub,_,_,n=SETS_V7[key]
        records=json.loads((root/sub/'PACKETS.json').read_bytes())['cases']
        if key=='evaluation':
            records=[r for r in records if r['split']==key]
        assert len(records)==n
        bank=folder/(key+'.npy')
        assert sha(bank)==json.loads((folder/'prefix.json').read_bytes())[key]['sha256']
        f=torch.from_numpy(np.load(bank,allow_pickle=False))
        who=np.array([r['speaker'] for r in records])
        # Only first-second features and speaker strata select group membership.
        for sp in sorted(set(who)):
            ids=np.flatnonzero(who==sp)
            ids=ids[nt.public_order(f[ids],True).numpy()]
            for ix in ids.reshape(-1,16):
                o,d,y,r,logs=panel(root/sub,[records[i] for i in ix],f[ix],net,pair,law,values,
                              out/str(len(plans)),9442+len(plans),fast)
                plans.append((key,ix,o,d,y,logs,dict(cohort=key,speaker=sp,**r)))
    # Score the integrated pre-serialization predictions only after all files have been read back.
    targets={k:nt.targets(root,k) for k in ('evaluation','external','replica')}
    results=[]
    archive={}
    for key in targets:
        x=nt.first(root,folder,key)
        m=nt.mid(root,key,range(len(x[0])))
        z=nt.reveal(root,key,range(len(x[0])))
        archive[key]=x,m,z
    from delivery import decide
    for key,ix,o,d,draw,logs,r in plans:
        s,t,mask,e,mid,z=logs
        x,cached_mid,cached_z=archive[key]
        h,u,v=nt.features(x,cached_mid,cached_z)
        ref=decide_replay(law,h[ix],values,u[ix],v[ix],decide)
        r['changes']=[int(np.sum(a!=b)) for a,b in zip(ref,(s,t,d,mask))]
        r['asr_error']=[float((left-right).abs().max()) for left,right in (
            (x[2][ix],e),(cached_mid[ix[s]],mid),(cached_z[-1][ix[t]],z[-1]))]
        assert all(torch.equal(arr[ix[t]],val) for arr,val in zip(cached_z[:2],z[:2]))
        def dense(live):
            early=x[2].clone()
            inter=cached_mid.clone()
            last=cached_z[-1].clone()
            if live:
                early[ix]=e
                inter[ix[s]]=mid
                last[ix[t]]=z[-1]
            a,b,l=integrate(nt.score_matrices(pair,(*x[:2],early),inter,(*cached_z[:2],early,last),targets[key]))
            i,j,k,mu=(s,t,d,mask) if live else ref
            moment=a[ix,k].copy()
            moment[i]=b[ix[i],k[i]]
            moment[j]=l[ix[j],mu//2,k[j]]
            return float(moment.mean())
        r['dense_live']=dense(True)
        r['dense_cached']=dense(False)
        y=tuple(v[ix] for v in targets[key])
        s=nt.loss(o,y)
        e=integrate((s,s,s[:,None,:]))[0]
        r['mean']=e[np.arange(16),d].mean()
        r['correct']=int((np.array(draw)==y[0].numpy()).sum())
        results.append(r)
    report=dict(seed=seed,fast=fast,rows=results,pooled=float(np.log(np.mean([r['mean'] for r in results]))/nt.GAMMA))
    (out/'run.json').write_text(json.dumps(report))
    print(json.dumps(report,separators=(',',':'),allow_nan=False))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:4]),fast='--fast' in sys.argv[4:])
