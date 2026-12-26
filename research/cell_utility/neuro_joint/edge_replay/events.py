"""Numeric records grouped by task. No caller IDs, prompts, or tool responses."""
from dataclasses import dataclass

import numpy as np

from ..amplitude.signals import check
from ..order_windows.order import sequence


@dataclass(frozen=True)
class Events:
    raw: np.ndarray
    y: np.ndarray
    lengths: np.ndarray
    sessions: np.ndarray
    anchors: int

    def valid(self):
        rows=len(self.raw)
        check(1<=self.anchors<=len(self.sessions)<=103)
        check(len(self.sessions)<=len(self.lengths)<=rows<=16384)
        check(self.raw.dtype==np.uint8 and self.raw.shape==(rows,64) and self.raw.max()<=1)
        check(self.y.shape==(rows,) and self.y.dtype==np.float64 and np.all(np.abs(self.y)==1))
        for v,cap,total in ((self.lengths,512,rows),(self.sessions,16384,len(self.lengths))):
            check(v.dtype==np.int32 and v.ndim==1 and np.min(v)>0 and np.max(v)<=cap and v.sum()==total)
        return self

    @property
    def storage(self):
        return sum(a.nbytes for a in (self.raw,self.y,self.lengths,self.sessions))

    def remove(self,anchor):
        if anchor:
            begin,end=1,len(self.sessions)
        else:
            begin,end=0,len(self.sessions)-7
        check(0<=begin<end and 1<=self.anchors-begin<=end-begin)
        low,high=int(self.sessions[:begin].sum()),int(self.sessions[:end].sum())
        rows=slice(int(self.lengths[:low].sum()),int(self.lengths[:high].sum()))
        fresh=Events(self.raw[rows].copy(),self.y[rows].copy(),self.lengths[low:high].copy(),
                     self.sessions[begin:end].copy(),self.anchors-begin)
        return fresh.valid(),rows


def prepare(groups,roster):
    packets,y,_=sequence(groups,roster)
    sessions=np.array([len(groups[k]) for k in roster],dtype=np.int32)
    lengths=np.array([len(p["features"]) for p in packets],dtype=np.int32)
    raw=np.array([row for p in packets for row in p["features"]],dtype=np.uint8)
    return Events(raw,y,lengths,sessions,15).valid()


@dataclass(frozen=True)
class Graph:
    parts: np.ndarray
    sums: np.ndarray
    edges: np.ndarray

    @property
    def storage(self):
        return self.parts.nbytes+self.sums.nbytes+self.edges.nbytes

    @staticmethod
    def derive(parts,sums):
        idx=np.argmax(sums,axis=1).astype(np.int32)
        idx[np.max(sums,axis=1)==0]=-1
        return Graph(parts,sums,idx)

    def remove(self,anchor):
        return self.derive(self.parts[1:].copy(),self.sums-self.parts[0]) if anchor else self


def initial(record):
    blocks=np.zeros((record.anchors,64,64),dtype=np.int32)
    episode=row=0
    for j in range(record.anchors):
        for _ in range(record.sessions[j]):
            end=row+record.lengths[episode]
            x=record.raw[row:end].astype(np.int32)
            blocks[j]+=x[1:].T @ x[:-1]
            row=end
            episode+=1
        np.fill_diagonal(blocks[j],0)
    return Graph.derive(blocks,blocks.sum(axis=0,dtype=np.int32))


def edges_array(values):
    return np.array([-1 if v is None else v for v in values],dtype=np.int32)


def edge_list(values):
    return [None if v==-1 else int(v) for v in values]
