"""Sample existing action intervals for private numerical feature extraction."""
import argparse
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import time

import av
import numpy as np
from windows import MANIFEST,check,digest

ACTION_SET="69c1ca2afe68b6a882ab420fdb98449cfae6510a7d25fd5ff878631c55e7c5cb"


def decode(path,row,events):
    check(path.stat().st_size==row['bytes'] and not path.is_symlink() and
          digest(path)==row['sha256'],'media source')
    views=(1,3,4,5,7)
    video=np.empty((len(events),len(views),224,224,3),dtype=np.uint8)
    sound=np.zeros((len(events),16000),dtype=np.float32)
    covered=np.zeros(sound.shape,dtype=bool)
    begins=[Fraction(e['begin']) for e in events]
    wants=sorted((t+Fraction(k,8),i,j) for i,t in enumerate(begins) for j,k in enumerate(views))
    index=0
    delay=0.
    with av.open(str(path)) as stream:
        v,a=stream.streams.video[0],stream.streams.audio[0]
        v.thread_count=a.thread_count=1
        end=max(begins)+1
        last={}
        for packet in stream.demux(v,a):
            for f in packet.decode():
                m=packet.stream.type
                check(f.pts is not None,'timestamps')
                t=Fraction(f.pts)*f.time_base
                check(m not in last or last[m]<t,'presentation order')
                last[m]=t
                if m=='video':
                    if index==len(wants) or t<wants[index][0]:
                        continue
                    arr=f.to_ndarray(format='rgb24')
                    r=(2*np.arange(224)+1)*f.height//448
                    c=(2*np.arange(224)+1)*f.width//448
                    while index<len(wants) and t>=wants[index][0]:
                        when,i,j=wants[index]
                        delay=max(delay,float(t-when))
                        check(t-when<Fraction(1,8),'image gap')
                        video[i,j]=arr[r[:,None],c[None,:]]
                        index+=1
                elif m=='audio':
                    # Read samples at the centers of the requested 16 kHz cells.
                    fs,n=f.sample_rate,f.samples
                    right=t+Fraction(n,fs)
                    if right<=begins[0] or t>=end:
                        continue
                    samples=None
                    for i,left in enumerate(begins):
                        if left>=right or left+1<=t:
                            continue
                        if samples is None:
                            raw=f.to_ndarray()
                            if not f.format.is_planar:
                                raw=raw.reshape(n,-1).T
                            check(raw.shape[1]==n and raw.dtype.kind in ('i','f'),'audio format')
                            samples=raw.astype(float).mean(axis=0)
                            if raw.dtype.kind=='i':
                                samples/=2**(8*raw.dtype.itemsize-1)
                        u=max(0,math.ceil((t-left)*16000-Fraction(1,2)))
                        b=min(16000,math.ceil((right-left)*16000-Fraction(1,2)))
                        if b<=u:
                            continue
                        start=(left-t+Fraction(2*u+1,32000))*fs
                        pos=(float(start)+np.arange(b-u)*fs/16000).astype(int)
                        check(pos.min()>=0 and pos.max()<n and not covered[i,u:b].any(),'timing')
                        sound[i,u:b]=samples[pos]
                        covered[i,u:b]=True
            if index==len(wants) and last.get('audio',-1)>end:
                break
    check(index==len(wants) and covered.all() and np.isfinite(sound).all(),'event coverage')
    check(digest(path)==row['sha256'],'source changed')
    return video,sound,delay


def run(root,manifest,selection,folder,result):
    os.umask(0o077)
    check(digest(selection)==ACTION_SET and digest(manifest)==MANIFEST,'inputs')
    blocks=json.loads(selection.read_bytes())
    source=json.loads(manifest.read_bytes())['inputs']
    folder.mkdir(mode=0o700)
    started=time.perf_counter()
    hashes=[]
    maxdelay=0.
    for i,(row,events) in enumerate(zip(source,blocks,strict=True)):
        check(row['experimental_split']==('train' if i>=8 else 'eval'),'split')
        v,a,d=decode(root/row['cache_relative_path'],row,events)
        path=folder/f'{i:02d}.npz'
        with path.open('xb') as f:
            np.savez(f,visual=v,audio=a)
        hashes.append(digest(path))
        maxdelay=max(maxdelay,d)
        print('decoded',i+1,round(time.perf_counter()-started,2),flush=True)
    with (folder/'seal.json').open('x') as f:
        print(json.dumps(hashes),file=f)
    n=sum(map(len,blocks))
    with result.open('x') as f:
        print(json.dumps(dict(selected=n,clips=len(hashes),seconds=time.perf_counter()-started,
                    video_timestamps=n*5,audio_samples=n*16000,max_delay_s=maxdelay,
                    manifest=MANIFEST,selection=ACTION_SET),indent=2,allow_nan=False),file=f)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for k in ('root','manifest','selection','folder','result'):
        parser.add_argument(k,type=Path)
    args=parser.parse_args()
    run(args.root,args.manifest,args.selection,args.folder,args.result)
