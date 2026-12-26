"""Separate user history digests and post-hoc service strata. No service ID enters features."""
import hashlib
import json
from types import SimpleNamespace

import numpy as np

from prefix import root
from transfer_domain.dialogue.events import REV,batches,git
from transfer_domain.methods.model import DEV,SCHEMA
from ..model import check


STRATA = ("known","unseen","mixed")


def read_blob(repo,oid):
    raw = git(repo,"cat-file","blob",oid)
    check(hashlib.sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==oid,"blob")
    return raw


def service_group(record,known):
    names = set(record["services"])
    check(bool(names),"empty service list")
    if names<=known:
        return "known"
    return "unseen" if names.isdisjoint(known) else "mixed"


def additional(repo,train,test):
    check(git(repo,"rev-parse",REV+":dev").decode().strip()==DEV,"dev")
    check(git(repo,"rev-parse",REV+":train/schema.json").decode().strip()==SCHEMA["train"],
          "schema")
    known = {row["service_name"] for row in json.loads(read_blob(repo,SCHEMA["train"]))}
    files = {name:oid for mode,kind,oid,name in map(str.split,git(repo,"ls-tree",DEV).decode().splitlines())
             if name!="schema.json"}
    check(sorted(files)==[f"dialogues_{k:03d}.json" for k in range(1,21)],"coverage")
    xs,ys,groups,types = [],[],[],[]
    seen,keys = set(),set()
    drop = dict(train=0,test=0,repeated=0)
    hashes = {}
    for name,oid in sorted(files.items()):
        raw = read_blob(repo,oid)
        records = json.loads(raw)
        hashes[name] = hashlib.sha256(raw).hexdigest()
        batch,_,labels,digests,flags = batches(records)
        check(not any(flags.values()) and len(labels)==len(set(labels)) and keys.isdisjoint(labels),
              "dialogue roster")
        keys.update(labels)
        mapping = np.full(len(records),-1)
        for i,digest in enumerate(digests):
            if digest in train:
                drop["train"] += 1
            elif digest in test:
                drop["test"] += 1
            elif digest in seen:
                drop["repeated"] += 1
            else:
                mapping[i] = len(types)
                types.append(service_group(records[i],known))
                seen.add(digest)
        ids = mapping[batch.group]
        keep = ids>=0
        groups.append(ids[keep])
        check((batch.features[:,64]==1.).all(),"intercept")
        xs.append(np.delete(batch.features[keep],64,axis=1).astype(np.float32))
        ys.append(batch.answers[keep,1].astype(np.float32))
    check(len(seen)==len(types) and seen.isdisjoint(train) and seen.isdisjoint(test)
          and len(seen)+sum(drop.values())==len(keys),"leakage")
    data = SimpleNamespace(x=np.vstack(xs),y=np.concatenate(ys),ids=np.concatenate(groups))
    check(np.array_equal(np.unique(data.ids),np.arange(len(types))),"empty")
    return data,np.array(types),dict(files=len(files),tree=DEV,file_digest=root(hashes),
          histories=root(sorted(seen)),raw_dialogues=len(keys),excluded=drop,kept=len(seen),
          steps=len(data.y),overlap=0)


def dialogue_values(z,q,y,ids,beta,target=None):
    check(np.all(np.diff(ids)>=0) and len(ids)==len(z)==len(q)==len(y),"order")
    starts = np.r_[0,np.flatnonzero(np.diff(ids))+1]
    size = np.diff(np.r_[starts,len(ids)])
    base = np.add.reduceat((y-q)**2,starts)/size
    masks = np.arange(512)
    if target is not None:
        forbidden = (1<<target)|(256 if target==0 else 0)
        masks = masks[(masks&forbidden)==0]
    values = np.full((len(starts),512),np.nan)
    for i in range(0,len(masks),32):
        active = masks[i:i+32]
        predictions = np.clip(q[:,None]+z@beta[:,active],0.,1.)
        loss = (predictions-y[:,None])**2
        means = np.add.reduceat(loss,starts,axis=0)/size[:,None]
        values[:,active] = base[:,None]-means
    check(np.all(values[:,0]==0.),"empty game")
    return base,values
