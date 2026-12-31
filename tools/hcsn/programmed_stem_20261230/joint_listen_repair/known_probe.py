"""Previously seen group summaries only."""
import material
import edges
import numpy as np
from pathlib import Path
import sys


def summary(w,y,extra):
    specs=[edges.analyse(a) for a in w]
    x=np.stack([edges.features(s)for s in specs])
    for group,mask in [('6',y==6),('8',y==8),*extra]:
        if not mask.any():continue
        z=x[mask]
        print(group,len(z),np.round(np.quantile(z,[.1,.5,.9],axis=0),4).tolist(),flush=True)


def old(held,storage):
    w=material.known(held)
    y=np.arange(len(w))%10
    data=np.load(storage,allow_pickle=False)
    for key,signals in [('clean',w),('noise',material.record.noise(w))]:
        z=data[key+'_native__z']
        top=z.argmax(1)
        print(key,'8 to 6 ranks',np.bincount((-z).argsort(1).argsort(1)[(y==8)&(top==6),8],minlength=10).tolist(),flush=True)
        summary(signals,y,[('error8',(y==8)&(top==6)),('non68',(y!=6)&(y!=8)&(top==6))])


if __name__=='__main__':
    old(*map(Path,sys.argv[1:]))
