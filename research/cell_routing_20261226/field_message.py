"""Fixed position and within-field messages. Only input features and field boundaries."""
from dataclasses import replace

import numpy as np

from method_data import sha
from prefix import require

CUES = (18,32,33,34,46,54,55,58)
MODES = ("old","ordinal","pooled","both")


def message(x,bound):
    n = np.diff(bound)
    require(x.shape==(bound[-1],64) and x.dtype==np.uint8 and int(bound[0])==0 and
            n.min()>=1 and n.max()<=64,"field boundary")
    width = np.repeat(n,n)
    j = np.arange(len(x))-np.repeat(bound[:-1],n)
    extra = np.empty((len(x),32),np.uint8)
    for p in range(6):
        extra[:,p] = (j>>p)&1
        extra[:,6+p] = ((width-1)>>p)&1
    for a,q in enumerate((j==1,j==width-1,j<4,j>=width-4)):
        extra[:,12+a] = q
    for i,k in enumerate(CUES):
        counts = np.add.reduceat(x[:,k],bound[:-1])
        extra[:,16+i] = np.repeat(counts>0,n)
        extra[:,24+i] = np.repeat(counts>1,n)
    return extra


def extend(d,aux,mode):
    require(mode in MODES and len(d.x)==len(aux),"mode")
    if mode=="old":
        return d
    x = np.zeros((len(d.x),96),np.uint8)
    x[:,:64] = d.x
    if mode in ("ordinal","both"):
        x[:,64:80] = aux[:,:16]
    if mode in ("pooled","both"):
        x[:,80:] = aux[:,16:]
    return replace(d,x=x)


def recode(d):
    """Give each distinct input a unique integer, serialized in the 64 original bit positions."""
    packed = np.packbits(d.x,axis=1,bitorder="little")
    raw = packed.view("V"+str(packed.shape[1])).ravel()
    unique,ids = np.unique(raw,return_inverse=True)
    ids = ids.reshape(-1).astype("<u8")
    require(np.array_equal(unique[ids],raw),"representation")
    x = np.unpackbits(ids.view(np.uint8).reshape(-1,8),axis=1,bitorder="little")
    return replace(d,x=x),dict(mapping=sha(unique.view(np.uint8)),n=len(unique),ids=sha(ids))
