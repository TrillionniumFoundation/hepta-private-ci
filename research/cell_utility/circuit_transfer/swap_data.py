"""Re-encode a public replay as hit masks for the fixed tool models."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

import symbol_score as ss
from symbol_score import tape,check,fit,f,HERE


def cells(root):
    rows,models = fit.bind(*fit.load(root/"pub80a"))
    check(rows==json.loads((HERE/"symbol_lock.json").read_bytes()),"model lock")
    return models


def project(test,topic,target,fold,models,block):
    episodes,events,sizes,states = [],[],[],[]
    for k in sorted(test["split"][topic][block]):
        for parts in test["examples"][target][k]:
            check(parts,"observed trial")
            sizes.append(len(parts))
            for row in parts:
                v = tape.unpack(row,k)
                events.append(v)
                old = v.history
                state = 2*int(len(old)>=8)+int(bool(old) and old[-1] not in f.e.ORIGINAL)
                check(state==2*v.step.x[3]+v.step.x[22],"state")
                states.append(state)
    truth = np.array([v.event.name for v in events])
    bits = np.zeros(len(truth),np.int64)
    counts = []
    for m in range(1,16):
        labels,mapping,q = models[fold,4,m]
        x = f.select(f.design(events,mapping),"CT")
        check(x.max()<=1 and x.min()>=0 and np.abs(q).max()<=8*2**24,"dot")
        y = (x.astype(float)@q.astype(float)).argmax(axis=1)
        match = np.asarray(labels)[y]==truth
        bits |= match.astype(np.int64)<<(m-1)
        counts.append(int(match.sum()))
    packed = (bits*4+np.asarray(states,np.int64)).tolist()
    offset = 0
    for n in sizes:
        episodes.append(packed[offset:offset+n])
        offset += n
    check(offset==len(events) and len(episodes)%4==0,"full trials")
    return episodes,counts


def stream(root,models,block):
    check(block in (1,2),"block")
    if block==2:
        archive = json.loads((HERE/"symbol_score.json").read_bytes())
    for p,code in enumerate("a" if block==1 else "abcd"):
        test = tape.read(root/("pub80"+code))
        check((test["domain"],test["mode"])==ss.PANELS[p],"source")
        if block==2:
            check(tape.identify(test)==archive["panels"][p]["corpus"],"identity")
        else:
            check(tape.identify(test)==json.loads((HERE/"symbol_receipt.json").read_bytes())["public"],
                  "training domain")
        for fold,(topic,target) in enumerate((a,b) for a in f.td.TOPICS for b in f.e.TARGETS):
            episodes,counts = project(test,topic,target,fold,models,block)
            if block==2:
                for m,n in enumerate(counts,1):
                    check(n==archive["panels"][p]["result"]["%d/4/%d"%(fold,m)][1],"fixed hits")
            yield fold,code,episodes


def digest(eps):
    return sha256(tape.wire(eps)).hexdigest()


def hit(entry,mask):
    return entry>>(mask+1)&1
