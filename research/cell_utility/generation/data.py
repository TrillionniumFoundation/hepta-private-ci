"""One-frame history before the current byte. The EOS token never enters a prefix."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import numpy as np

from prefix import root
from transfer_domain.dialogue import events
from transfer_domain.methods.score import dev_files
from transfer_domain.recursive.fit import require

HERE = Path(__file__).resolve().parent
VOCAB = 257
BOS = 257
END = 256
SLOTS = 8192
WIDTHS = (1,257,SLOTS,SLOTS,SLOTS)
BASE = (0,1,258,8450,16642)
ROWS = sum(WIDTHS)


def bucket(text):
    match = events.TOKEN.search(text.lower())
    if not match:
        return 0
    return hashlib.sha256(match.group().encode("ascii")).digest()[0]%16


def dialogues(items):
    groups = []
    for item in items:
        pending = None
        rows = []
        for t in item["turns"]:
            if t["speaker"]=="USER":
                pending = bucket(t["utterance"])
                continue
            require(t["speaker"]=="SYSTEM","role")
            if pending is not None:
                rows.append((pending,t["utterance"].encode("utf8")))
            pending = None
        require(rows,"empty group")
        groups.append(rows)
    return groups


def indexes(history,topic):
    require(history.shape[-1]==5,"length")
    a,b,c,d,e = (history[...,j].astype(np.int64) for j in range(5))
    order1 = np.where(e==BOS,256,e)
    pair = (263*d+e)%SLOTS
    order5 = ((((a*263+b)*263+c)*263+d)*263+e)%SLOTS
    extra = (409*topic+pair)%SLOTS
    return (np.zeros_like(e),order1+1,pair+BASE[2],order5+BASE[3],extra+BASE[4])


@dataclass
class Panel:
    answer: np.ndarray
    ids: tuple
    decoy: np.ndarray
    group: np.ndarray
    strings: list
    size: np.ndarray


def project(groups):
    require(len(groups)>1,"shift requires adjacent group")
    n = sum(len(g) for g in groups)
    topics = np.empty(n,dtype=np.int64)
    shifted = np.empty_like(topics)
    owners = np.empty_like(topics)
    texts = []
    for i,rows in enumerate(groups):
        donor = groups[(i+1)%len(groups)]
        for j,(k,b) in enumerate(rows):
            ix = len(texts)
            topics[ix] = k
            shifted[ix] = donor[min(j,len(donor)-1)][0]
            owners[ix] = i
            texts.append(b)
    size = np.fromiter((len(b)+1 for b in texts),dtype=np.int64)
    packed = np.full(int(size.sum())+5*n,BOS,dtype=np.int16)
    at = 0
    for b in texts:
        at += 5
        packed[at:at+len(b)] = np.frombuffer(b,dtype=np.uint8)
        at += len(b)
        packed[at] = END
        at += 1
    positions = np.flatnonzero(packed!=BOS)
    history = packed[positions[:,None]+np.arange(-5,0)[None,:]]
    require((history!=END).all(),"context crosses response")
    ids = indexes(history,np.repeat(topics,size))
    decoy = (409*np.repeat(shifted,size)+ids[2]-BASE[2])%SLOTS+BASE[4]
    return Panel(packed[positions].astype(np.int64),ids,decoy,owners,texts,size)


def stream(repo,split):
    dev = split=="dev"
    folder = HERE.parent/"transfer_domain"/("methods" if dev else "dialogue")
    lock = json.loads((folder/("frozen.json" if split=="train" else "results.json")).read_bytes())
    src = dev_files(repo) if dev else events.data(repo,split)
    files,ids = {},[]
    for i,(file,sha,items) in enumerate(src):
        require(lock["files"][file]==sha,"dialogue file")
        ids.extend(d["dialogue_id"] for d in items)
        files[file] = sha
        yield i,project(dialogues(items))
    require(files==lock["files"] and len(set(ids))==len(ids),"roster")
    if split!="train":
        require(root(sorted(ids))==lock["roster" if dev else "test_roster"],"roster")
