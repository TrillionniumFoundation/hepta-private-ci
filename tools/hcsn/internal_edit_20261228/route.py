"""English diagnostic routing using only an installed drive and a phrase index."""
import argparse
import json
from pathlib import Path
import re

import numpy as np

from .local import Local
from .infer import Installed
from ..renewal_evidence_20261228.spectral import columns


def matches(text,table,length):
    words = re.findall('[a-z0-9]+',text.casefold())
    for i in range(len(words)):
        for j in range(i+1,min(i+length,len(words))+1):
            idx = table.get(' '.join(words[i:j]))
            if idx is not None:
                yield idx, i*3//len(words)


def extract(texts,vocab,values):
    table = {term:i for i,term in enumerate(vocab)}
    if len(table)!=len(vocab) or values.shape!=(len(vocab),4):
        raise ValueError('inconsistent index or outputs')
    length = max(len(k.split()) for k in vocab)
    raw = np.zeros((len(texts),4,4),dtype=np.float32)
    for j,t in enumerate(texts):
        for k,bin_id in set(matches(t,table,length)):
            raw[j,bin_id] += values[k]
    return raw


def classify(raw):
    scores = raw.sum(axis=1)
    v = np.sort(scores,axis=1)
    return np.where((v[:,-1]>=1)&(v[:,-1]-v[:,-2]>=.5),scores.argmax(axis=1)+1,0)


def route(model,texts,full=False):
    vocab = model.m['vocabulary']
    ids = np.arange(len(vocab))
    if full:
        _,words = model.queries(ids)
    else:
        _,words,_ = model.probe(ids)
    raw = extract(texts,vocab,words)
    lexical = classify(raw)
    v = np.clip(raw,-1,1)
    feat = np.concatenate([v,v!=0,np.zeros_like(v),np.ones_like(v)],axis=2)
    x = np.concatenate([feat,np.sqrt(1-feat*feat)],axis=2)
    unique,idx = np.unique(x,axis=0,return_inverse=True)
    d = model.cfg.width
    c = columns(d)
    w = ((.36*c[:,32:36]+.64*c[:,36:40]).T*(8/np.sqrt(d))).astype('<f4')
    score = []
    for start in range(0,len(unique),768):
        h,_,_ = model.forward(unique[start:start+768])
        score.append(h[:,-1]@w.T)
    y = np.concatenate(score)[idx.reshape(-1)]
    s = np.sort(y,axis=1)
    decisions = np.where((s[:,-1]>=.143)&(s[:,-1]-s[:,-2]>=.032),1+y.argmax(axis=1),0)
    return dict(actions=decisions.tolist(),lexical=lexical.tolist(),patterns=len(unique),
                drive_matrices=len(model.modified),used=len(model.used))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('parent',type=Path)
    p.add_argument('installed',type=Path)
    p.add_argument('manifest_sha256')
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--text',action='append')
    g.add_argument('--requests',type=Path)
    p.add_argument('--full',action='store_true')
    a = p.parse_args()
    items = a.text or json.loads(a.requests.read_bytes())
    if not isinstance(items,list) or not items or not all(isinstance(s,str) for s in items):
        raise ValueError('expected nonempty list of strings')
    cls = Installed if a.full else Local
    with cls(a.parent,a.installed,a.manifest_sha256) as model:
        result = route(model,items,a.full)
    import sys
    if any(k.endswith('semantic_stem_20261228.lexicon') for k in sys.modules):
        raise RuntimeError('external phrase weights imported')
    print(json.dumps(result))
