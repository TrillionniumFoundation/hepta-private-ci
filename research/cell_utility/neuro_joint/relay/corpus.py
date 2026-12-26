"""Pinned read-only train or test corpus. No development examples."""
from dataclasses import dataclass

import numpy as np

from prefix import root
from transfer_domain.dialogue.events import batches, data, TREE
from .model import check


EXPECTED = {"train":(16142,164982),"test":(4201,42297)}


@dataclass
class Corpus:
    x: np.ndarray
    y: np.ndarray
    ids: np.ndarray
    half: np.ndarray
    histories: np.ndarray
    meta: dict

    def rows(self,side):
        return np.flatnonzero(self.half[self.ids]==side)


def load(repo,split):
    dialogs,steps = EXPECTED[split]
    x = np.empty((steps,320),dtype=np.float32)
    y = np.empty(steps,dtype=np.float32)
    index = np.empty(steps,dtype=np.int32)
    files,seen,history = {},set(),[]
    offset = 0
    for name,oid,records in data(repo,split):
        batch,_,keys,contents,audit = batches(records)
        check(len(set(keys))==len(keys) and seen.isdisjoint(keys) and
              not any(audit.values()),"changed coverage")
        files[name] = oid
        n = len(batch.group)
        target = slice(offset,offset+n)
        x[target,:64] = batch.features[:,:64]
        x[target,64:] = batch.features[:,65:]
        check((batch.features[:,64]==1).all(),"intercept")
        y[target] = batch.answers[:,1]
        index[target] = batch.group+len(history)
        seen.update(keys)
        history.extend(contents)
        offset += n
    check(offset==steps and len(history)==len(seen)==dialogs,"missing rows")
    check(np.all(np.bincount(index)>0),"scoreless dialogue")
    half = np.array([int(s[-1],16)%2 for s in history],dtype=np.int8)
    split_counts = {}
    for j,k in enumerate(("A","B")):
        mask = half[index]==j
        split_counts[k] = dict(dialogues=int((half==j).sum()),steps=int(mask.sum()),
                               calls=int(y[mask].sum()))
    meta = dict(files=len(files),file_digest=root(files),tree=TREE[split],
                history_digest=root(sorted(set(history))),unique_histories=len(set(history)),
                dialogues=dialogs,steps=steps,parts=split_counts)
    return Corpus(x,y,index,half,np.array(sorted(set(history))),meta)
