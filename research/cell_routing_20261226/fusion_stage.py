"""Precompute scores for all possible past action relations. No task labels in the scoring function."""
from dataclasses import dataclass
import json
from pathlib import Path
import sys

import numpy as np

from action_edge import rank,recover
from choice_compare import test_tape
from method_data import WIDTH,HISTORY,relation,sha
from method_model import score
from method_stage import sources
from prefix import require
from style_stage import recover as style

LOCK = ("fusion_stage.py","FUSION_PLAN.md","method_model.py","action_edge.py","style_stage.py",
        "style_sources.json","style_eval.json","fedref.json")


@dataclass
class Tables:
    basic: np.ndarray
    active: np.ndarray
    index: np.ndarray
    order: np.ndarray

    def gather(self,ix,previous):
        require(np.all((previous>=-1)&(previous<len(self.order))),"history range")
        return self.active[ix[:,None],np.arange(len(self.order)),self.index[previous]]

    def identity(self):
        return dict(n=len(self.basic),m=len(self.order),types=self.active.shape[2],
                    digests={k:sha(v) for k,v in self.__dict__.items()},
                    min_score=min(int(self.basic.min()),int(self.active.min())),
                    max_score=max(int(self.basic.max()),int(self.active.max())))


def collapse(catalog,order):
    """order maps each local name index to the canonical action ID."""
    m = len(catalog)
    forward = np.argsort(order)
    r = relation(catalog)[np.r_[forward,m]][:,forward]
    codes = np.empty((m+1,m),np.int32)
    flags = []
    for j in range(m):
        v,p = np.unique(r[:,j],axis=0,return_inverse=True)
        codes[:,j] = p.reshape(-1)
        flags.append(v)
    count = max(map(len,flags))
    bank = np.zeros((m,count,HISTORY),np.uint16)
    for j,v in enumerate(flags):
        bank[j,:len(v)] = v
    require(np.array_equal(bank[np.arange(m),codes],r),"relationship")
    return bank,codes


def compute(catalog,base,gate,order,w,p):
    bank,codes = collapse(catalog,order)
    f = np.argsort(order)
    ix = np.flatnonzero(gate)
    sizes = len(ix),len(catalog),bank.shape[1]
    basic = np.empty(sizes[:2],np.int64)
    active = np.empty(sizes,np.int64)
    for j in range(0,len(ix),128):
        rows = ix[j:j+128]
        z = base[rows][:,f]
        basic[j:j+128] = rank(z,w)
        a = np.empty((len(rows),*bank.shape[:2],WIDTH),np.uint16)
        a[:,:,:,:-HISTORY] = z[:,:,None,:]
        a[:,:,:,-HISTORY:] = bank[None]
        active[j:j+128] = score(a.reshape(len(rows),-1,WIDTH),p).reshape(a.shape[:3])
    return Tables(basic,active,codes,order)


def save(work,root,tape,sx,styles,out,versions):
    ref,gate = test_tape(root,tape)
    w,heads = recover(work)
    for i in versions:
        d,back = style(root,sx,ref,styles,i)
        tables = compute(d.catalog,d.base,gate,back,w,heads["bp"])
        record = dict(source=sources(LOCK),gate=sha(gate),version=i,result=tables.identity())
        for k,v in tables.__dict__.items():
            np.save(out/f"{i}_{k}",v,allow_pickle=False)
        (out/f"tables{i}.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
        print(i,record["result"]["types"],record["result"]["min_score"],record["result"]["max_score"],flush=True)
        del d,tables


def load(folder,gate,i):
    record = json.loads((folder/f"tables{i}.json").read_text())
    t = Tables(*(np.load(folder/f"{i}_{k}.npy",mmap_mode="r",allow_pickle=False)
                 for k in ("basic","active","index","order")))
    require(record==dict(source=sources(LOCK),gate=sha(gate),version=i,result=t.identity()),"scores")
    require(t.basic.shape[0]==gate.sum() and
            max(abs(record["result"][k]) for k in ("max_score","min_score"))<1<<55,"integer bounds")
    return t


if __name__=="__main__":
    save(*(Path(p) for p in sys.argv[1:7]),[int(v) for v in sys.argv[7:]])
