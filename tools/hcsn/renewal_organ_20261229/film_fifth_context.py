"""Quantized two-sided acoustic keys. No normalization after a single Q15 decode."""
from pathlib import Path
import numpy as np
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from film_context import Context,geometry
from film_seek import frames
from film_enroll import MODES
from film_ear import file,check
from ctx598_native import quantize
def open_bank(path,pin,labels):
    check(file(path)==pin,'admitted memory')
    with np.load(path,allow_pickle=False)as z:
        check(set(z.files)==set(MODES)|{'routes','spans','groups','order'},'fields')
        bank={k:z[k]for k in z.files}
    seq=bank['order']
    K=len(seq)
    check(seq.dtype=='<i4'and sorted(seq.tolist())==list(range(K))and 0<K<=768,'index')
    words=bank['routes']
    check(words.dtype=='S3'and words.shape==(K,),'programs')
    keys=sorted(set(labels))
    tags=np.array([1<<keys.index(words[j].decode('ascii'))for j in seq],dtype='<i8')
    spans=bank['spans']
    check(spans.dtype=='<i4'and spans.shape==(K,4)and np.all(np.diff(spans,axis=1)>=0)
       and spans[0,0]==0 and (spans[:,2]==spans[:,1]).all()
       and np.array_equal(spans[:-1,3],spans[1:,0])
       and (spans[:,3]-spans[:,0]).max()<=4096,'geometry')
    for mode in MODES:
        w=bank[mode]
        check(w.dtype=='<i2'and w.shape==(spans[-1,3],20)and w.min()>=-32767,'quantized')
    return bank,tags
def extra_costs(engine,features,subset,bank):
    mix=None
    J=np.ascontiguousarray(bank['spans'][bank['order']],dtype='<i4')
    for mode in MODES:
        Y=np.ascontiguousarray(bank[mode],dtype='f4')/np.float32(32767)
        X,off=frames(features[mode],2)
        I=geometry(off,(subset['start'],subset['end']),2,2)
        check(X.flags.c_contiguous and Y.flags.c_contiguous and X.dtype==Y.dtype==np.float32,'float')
        check(I.min()>=0 and I.max()<=len(X)and (np.diff(I,axis=1)>=0).all(),'query')
        m,n=len(I),len(J)
        check(0<m*n<=16000000,'extent')
        dist=np.empty((m,n),dtype='<f4')
        engine.fn(*(a.ctypes.data for a in (X,I,Y,J)),m,n,.14,engine.workers,dist.ctypes.data)
        check(np.isfinite(dist).all()and dist.min()>=0,'DTW')
        dist=dist.reshape(len(features[mode]),-1,n)
        if mode=='raw':
            mix=dist*np.float32(.5)
        else:mix+=np.float32(.25)*dist
    return quantize(mix)
