"""Load immutable local Git objects, then project only visible pre-decision history."""
from dataclasses import dataclass
import hashlib
import json
import re
import subprocess

import numpy as np

from prefix import root
from ..freeze import features,matrix
from ..recursive.fit import require

REV = "e852981ae34990f4358979625854259302feaa78"
TREE = dict(train="e51ac0bf13ec1b3f76533ae2816d47f4012dd911",
            test="404e6e003a2dd027bcbdc7c2fa0661323c6eca19")
COUNTS = dict(train=127,test=34)
TOKEN = re.compile("[a-z0-9]+")


def git(repo,*args):
    return subprocess.check_output(["git","--no-lazy-fetch","-C",str(repo),*args])


def catalog(repo,split):
    obj = REV+":"+split
    require(git(repo,"rev-parse",obj).decode().strip()==TREE[split],"wrong tree")
    rows = git(repo,"ls-tree",obj).decode().splitlines()
    names = [(name,sha) for mode,kind,sha,name in map(str.split,rows) if name!="schema.json"]
    require([name for name,sha in names]==[f"dialogues_{j:03d}.json"
            for j in range(1,COUNTS[split]+1)],"missing or extra dialogues")
    return names


def data(repo,split):
    for name,oid in catalog(repo,split):
        raw = git(repo,"cat-file","blob",oid)
        require(hashlib.sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==oid,"bad dialogue blob")
        yield name,hashlib.sha256(raw).hexdigest(),json.loads(raw)


def tokens(text):
    return TOKEN.findall(text.lower())[:64]


def lexical(words):
    a = np.zeros(256)
    for word in set(words):
        d = hashlib.sha256(word.encode("ascii")).digest()
        a[d[0]] += 1 if d[1]&1 else -1
    n = np.linalg.norm(a)
    return a/n if n else a


def call_names(turn):
    names = [f["service_call"]["method"] for f in turn["frames"]
             if "service_call" in f and f["service_call"] is not None]
    require(all(type(s) is str and s for s in names),"empty service method")
    return names


def parse(dialogue):
    history = []
    users = tool_returns = 0
    words,items,after = [],[],[]
    skipped = parallel = 0
    role = None
    for turn in dialogue["turns"]:
        if turn["speaker"]=="USER":
            users += 1
            words.append(tokens(turn["utterance"]))
            role = "user"
            continue
        require(turn["speaker"]=="SYSTEM","unexpected speaker")
        if role=="user":
            x = features(role,history,users,tool_returns,0,False)
            v = lexical(words[-1])
        # Read the current service annotation after the current inputs have been constructed.
        calls = call_names(turn)
        if role=="user":
            items.append((x,v,int(bool(calls))))
        else:
            skipped += 1
        if calls:
            history.append(calls[0])
            tool_returns += len(calls)
            parallel += int(len(calls)>1)
            after.append((features("tool",history,users,tool_returns,len(calls),
                                   len(calls)>1),lexical(words[-1] if words else []),0))
        history.append("")
        role = "assistant"
    return items,after,root(words),skipped,parallel


@dataclass
class Batch:
    features: np.ndarray
    answers: np.ndarray
    group: np.ndarray


def batch(items):
    if not items:
        return Batch(np.empty((0,321)),np.empty((0,2)),np.empty(0,dtype=int))
    x,y = matrix([(x,label) for k,(x,v,label) in items])
    return Batch(np.c_[x,np.stack([v for k,(x,v,label) in items])],y,
                 np.array([k for k,item in items]))


def batches(dialogues):
    regular,biased = [],[]
    keys,contents = [],[]
    skipped = parallel = 0
    for i,d in enumerate(dialogues):
        items,extra,word_id,miss,multi = parse(d)
        keys.append(d["dialogue_id"])
        contents.append(word_id)
        skipped += miss
        parallel += multi
        regular.extend((i,v) for v in items)
        biased.extend((i,v) for v in extra)
    return batch(regular),batch(biased),keys,contents,dict(skipped=skipped,parallel=parallel,
        empty=len(dialogues)-len({i for i,_ in regular}))
