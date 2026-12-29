"""Offline advisory events, address probes or routing of one or more English requests."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .archive import load
from .margin import deferrals
from .engine import PINS,columns,need
from ..internal_edit_20261228.route import classify, extract
from ..renewal_evidence_20261228.session import Cell


def route(model,words,texts):
    need(model.fields is not None and texts and all(type(s) is str for s in texts),"text mode")
    m = words.read_bytes()
    need(sha256(m).hexdigest()==next(p for p in PINS.values() if p["parent"]==model.parent)["manifest"],"vocabulary pin")
    vocab = json.loads(m)["vocabulary"]
    _,table,_ = model.probe(np.arange(len(vocab)))
    raw = extract(texts,vocab,table)
    lexical = classify(raw)
    v = np.clip(raw,-1,1)
    a = np.concatenate((v,v!=0,np.zeros_like(v),np.ones_like(v)),axis=-1)
    x = np.concatenate((a,np.sqrt(1-a*a)),axis=-1)
    unique,ids = np.unique(x,axis=0,return_inverse=True)
    d = model.cfg.width
    c = columns(d)
    read = ((.36*c[:,32:36]+.64*c[:,36:40]).T*(8/np.sqrt(d))).astype("<f4")
    scores = []
    for start in range(0,len(unique),32):
        h,_,_ = model.forward(unique[start:start+32])
        scores.append(h[:,-1]@read.T)
    s = np.concatenate(scores)[ids.reshape(-1)]
    v = np.sort(s,axis=1)
    picked = np.where((v[:,-1]>=.143)&(v[:,-1]-v[:,-2]>=.032),s.argmax(axis=1)+1,0)
    return dict(choices=picked.tolist(),lexical=lexical.tolist(),patterns=len(unique))


def run(model,events):
    original = json.loads(events.read_bytes())
    need(original["manifest_sha256"]==model.parent,"wrong request parent")
    cell = Cell(model,model.identity,original["source"])
    result = cell.run(original["events"], original["source"],0,0)
    signals = result["signals"]
    legal = np.asarray(original["events"])[:,12:16]>0
    denied = deferrals(np.asarray(signals["ACT"]),np.asarray(signals["VERIFY"]),legal)
    result["margin_deferred"] = np.flatnonzero(denied).tolist()
    result["proposal"] = [None if skip else k for skip,k in zip(denied,result["proposal"])]
    return result


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("size",choices=tuple(PINS))
    p.add_argument("--base",action="store_true")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--events",type=Path)
    group.add_argument("--keys",type=int,nargs="+")
    group.add_argument("--text",action="append")
    p.add_argument("--metadata",type=Path)
    a = p.parse_args()
    m = load(a.archive,a.size,not a.base)
    if a.events:
        result = run(m,a.events)
    elif a.keys:
        raw,decoded,_ = m.probe(np.asarray(a.keys))
        result = dict(keys=a.keys,response=raw.tolist(),values=decoded.tolist())
    else:
        need(a.metadata is not None,"pass the pinned body.json for this size")
        result = route(m,a.metadata,a.text)
    print(json.dumps(dict(identity=m.identity,advisory=True,output=result),allow_nan=False))
