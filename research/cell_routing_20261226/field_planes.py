"""Directly editable local Bernoulli tables and their narrow native indexer."""
import ctypes as C
from pathlib import Path
import subprocess

import numpy as np

from argument_model import eligible,CLIP
from prefix import HERE,require

# All masks include omit, default, enum, optional, open, time, date, mentioned.
BASE = (0,1,2,3,8,9,10,18)
TAIL = (
    (11,12,13,14,15,16,17,26),
    (20,21,22,23,24,25,27,28),
    (32,33,34,35,36,37,42,43),
    (13,14,42,43,44,45,46,47),
    (13,14,46,47,48,49,50,52),
    (15,16,39,40,41,50,51,54),
    (32,33,34,38,53,54,55,62),
    (36,37,41,43,55,58,59,60),
    (11,13,14,52,55,56,57,66),
    (15,32,33,43,54,58,64,65),
    (20,32,54,64,65,66,70,71),
    (13,14,64,65,70,71,76,77),
    (15,32,34,42,43,78,79,88),
    (23,25,32,33,80,81,82,83),
    (13,14,46,47,84,85,86,92),
    (15,36,54,58,88,89,93,95))
MASK = np.array([BASE+t for t in TAIL],np.uint8)
PLANES,CELLS = 16,65536
ALPHA = (0.25,1,4,16,64)
require(MASK.shape==(16,16) and all(len(set(m))==16 for m in MASK),"feature mask")


def build(out):
    subprocess.run(["g++","-O3","-std=c++17","-fPIC","-Wall","-Wextra","-Werror","-shared",
                    str(HERE/"field_planes.cc"),"-o",str(out)],check=True)


class Native:
    def __init__(self,path):
        self.lib = C.CDLL(str(Path(path).resolve(strict=True)))
        for k in ("project","accumulate","gather"):
            fn = getattr(self.lib,k)
            fn.argtypes = (C.c_size_t,C.c_void_p,C.c_void_p,C.c_void_p)
            fn.restype = C.c_int

    def keys(self,x):
        require(x.ndim==2 and x.shape[1] in (64,96) and x.dtype==np.uint8 and x.max()<=1,"binary input")
        packed = np.zeros((len(x),12),np.uint8)
        packed[:,:x.shape[1]//8] = np.packbits(x,axis=1,bitorder="little")
        keys = np.empty((len(x),PLANES),np.uint16)
        require(self.lib.project(len(x),packed.ctypes.data,MASK.ctypes.data,keys.ctypes.data)==0,"project")
        return keys

    def count(self,codes,labels):
        validate(codes)
        require(labels.shape==(len(codes),) and labels.dtype==np.uint8 and labels.flags.c_contiguous,"labels")
        out = np.zeros((PLANES,CELLS,2),np.int64)
        require(self.lib.accumulate(len(codes),codes.ctypes.data,labels.ctypes.data,out.ctypes.data)==0,"count")
        return out

    def score(self,codes,w):
        validate(codes)
        require(w.shape==(PLANES,CELLS) and w.dtype==np.int64 and w.flags.c_contiguous and
                w.flags.aligned,"scores")
        out = np.empty(len(codes),np.int64)
        require(self.lib.gather(len(codes),codes.ctypes.data,w.ctypes.data,out.ctypes.data)==0,"ranking")
        return out


def validate(keys):
    require(keys.ndim==2 and keys.shape[1]==PLANES and keys.dtype==np.uint16 and
            keys.flags.c_contiguous and keys.flags.aligned,"key format")


def outcomes(d,parts=(0,1,2,3)):
    require(len(set(parts))==len(parts) and all(type(j) is int and 0<=j<4 for j in parts),"shards")
    valid = np.zeros(len(d.target),bool)
    valid[eligible(d)] = True
    if len(parts)<4:
        group = np.repeat(d.group[d.call],np.diff(d.field_end))
        valid &= np.isin(group%4,parts)
    labels = np.repeat(np.where(valid,0,2).astype(np.uint8),np.diff(d.bound))
    labels[d.target[valid]] = 1
    return labels


def edit(stats,alpha):
    """Log odds with alpha pseudo-observations split at the empirical overall rate."""
    require(stats.shape==(PLANES,CELLS,2) and stats.dtype==np.int64 and 0<=stats.min() and
            stats.max()<=10**9 and alpha in ALPHA,"count range")
    mass = stats.sum(axis=1)
    require(np.all(mass==mass[0]) and min(mass[0])>0,"mass")
    z = stats+alpha*(mass[0]/mass[0].sum())
    return np.rint(CLIP*np.log(z[:,:,1]/z[:,:,0])).astype(np.int64)
