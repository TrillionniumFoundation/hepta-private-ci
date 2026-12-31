"""Private paired features. The model only accepts numbers separated from the target table."""
import zipfile,collections
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from grid_video import try_crop,SHAPE
from grid_catalog import Catalog,files
from grid_sound import sound

def extract(src,source,part,workers=5,progress=False):
    tab=Catalog(src,part,False)
    n=len(tab.rows)
    meta=np.full((n,3),-1,dtype='<i4')
    valid=np.zeros((n,2),dtype=bool)
    A=np.zeros((n,12,32),dtype='<f4')
    V=np.zeros((n,*SHAPE),dtype='<f4')
    T=np.zeros(n,dtype='<f8')
    fails=collections.Counter();video=collections.Counter();regions=[]
    try:
        with zipfile.ZipFile(source)as archive, ThreadPoolExecutor(max_workers=workers)as pool:
            names=files(archive,part)
            pending=collections.deque()
            def finish():
                i,f=pending.popleft()
                tag,v,region=f.result()
                video[tag]+=1
                if tag=='ok':
                    valid[i,1]=True;V[i]=v;regions.append(region)
            for i,((who,cond,y),flag,packet)in enumerate(tab.cases(with_targets=(part=='dev'))):
                meta[i]=[who,int(cond=='l'),y]
                if packet is None:fails[flag]+=1;continue
                data=tab.read(packet)
                if data is None:fails['waveform']+=1;continue
                x,a,b=data
                A[i]=sound(x,a,b);T[i]=b-a;valid[i,0]=True
                key=packet[0]
                job=(archive.read(names[key]),a,b,len(x)/16000)if key in names else None
                pending.append((i,pool.submit(try_crop,job)))
                if len(pending)>=2*workers:finish()
                if progress and (i+1)%500==0:print('processed',i+1,flush=True)
            while pending:finish()
    finally:tab.close()
    assert n==valid[:,0].sum()+sum(fails.values())
    assert valid[:,0].sum()==sum(video.values())
    assert sum(1 for _ in regions)==valid[:,1].sum()
    report=dict(rows=n,subjects=int(len(set(meta[:,0]))),missing=dict(fails),front=dict(video))
    if part=='dev'and regions:
        report['quantiles_y_x_frames_delta']=np.quantile(regions,[0.,.01,.25,.5,.75,.99,1.],axis=0).tolist()
    return dict(A=A,V=V,T=T,valid=valid),meta,report

def development(src,out):
    from grid_source import front_source
    f=front_source(src)
    inputs,y,report=extract(src,f,'dev',progress=True)
    report['private_bytes']=sum(z.nbytes for z in inputs.values())+y.nbytes
    np.savez(out,**inputs,meta=y)
    return report
