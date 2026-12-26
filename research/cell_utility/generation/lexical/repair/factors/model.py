"""Exact arithmetic for the 18-component binary prediction model."""
from dataclasses import dataclass
import numpy as np

from ....data import require
from ..fit import dictionary,BITS


def errors(x,labels):
    return np.count_nonzero(dictionary(x)[:,None,:]!=BITS[labels][:,:,None],axis=0)


def transport(table):
    require(table.shape==(9,18) and table.min()>=0 and table.max()<=41,"endpoint bound")
    payload = np.asarray(table,np.uint8).tobytes()
    packed = np.packbits(table==0).tobytes()
    require((len(payload),len(packed))==(162,21),"payload sizes")
    received = np.frombuffer(payload,np.uint8).reshape(9,18).astype(np.int64)
    zero = np.unpackbits(np.frombuffer(packed,np.uint8),count=162).reshape(9,18)
    require(np.array_equal(received,table) and np.array_equal(zero,table==0),"round trip")
    return received


def weights(table):
    return np.array([[4**int(row.max()-v) for v in row] for row in table],dtype=object)


def mask(values):
    return values.astype(np.int64)@(1<<np.arange(9))


@dataclass(repr=False)
class Forecast:
    guess: np.ndarray
    certificate: np.ndarray
    margin: np.ndarray
    mass: np.ndarray


def consensus(d,table):
    live = (table==0).astype(np.int64)
    yes = d.astype(np.int64)@live.T
    sizes = live.sum(axis=1)
    sure = ((sizes>0)&((yes==0)|(yes==sizes))).all(axis=1)
    return np.where(sure,mask(yes>0),-1)


def estimate(d,table):
    w = weights(table)
    margin = (2*d.astype(np.int64)-1)@w.T
    return Forecast(mask(margin>0),consensus(d,table),margin,w.sum(axis=1))


def propose(x,a,b):
    d = dictionary(x)
    left,right,pooled = estimate(d,a),estimate(d,b),estimate(d,a+b)
    mean = mask(left.margin*right.mass+right.margin*left.mass>0)
    tied = d[:,(a+b).argmin(axis=1)]
    constants = d[:,(a+b)[:,:2].argmin(axis=1)]
    return dict(left=(left.guess,left.certificate),right=(right.guess,right.certificate),
                average=(mean,pooled.certificate),merged=(pooled.guess,pooled.certificate),
                stump=(mask(tied),pooled.certificate),constant=(mask(constants),pooled.certificate))
