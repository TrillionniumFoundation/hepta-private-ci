"""Smoothed next-byte log loss. No text export."""
from collections import Counter

import numpy as np

from .data import indexes,BOS,END,VOCAB,require


def probabilities(m,total,rows,y,decoy=None):
    i,j,k,l,u = rows
    p0 = (m[i,y]+1/256)/(total[i]+VOCAB/256)
    def add(index,lower):
        return (m[index,y]+16*lower)/(total[index]+16)
    p1 = add(j,p0)
    p2 = add(k,p1)
    p5 = add(l,p2)
    def mixed(t):
        return add(l,.75*p2+.25*add(t,p1))
    result = dict(unigram=p0,one=p1,two=p2,five=p5,primary=mixed(u))
    if decoy is not None:
        result["shifted"] = mixed(decoy)
    return result


def sample(m,seed=24122692):
    rng = np.random.default_rng(seed)
    total = m.sum(axis=1)
    for u in range(16):
        for _ in range(16):
            hist = [BOS]*5
            out = bytearray()
            for i in range(257):
                r = indexes(np.array(hist[-5:]),u)
                p = probabilities(m,total,r,np.arange(VOCAB))["primary"]
                require((p>0).all() and abs(p.sum()-1)<1e-12,"probability")
                token = int(rng.choice(VOCAB,p=p))
                if token==END or i==256:
                    break
                out.append(token)
                hist.append(token)
            yield bytes(out),token==END


def generation(m,seen):
    stats = Counter(draws=0,duplicates=0,empty=0,match=0,utf8=0,stopped=0,
                    valid_stopped=0,stopped_match=0)
    used = set()
    lengths = []
    for b,done in sample(m):
        ok = True
        try:
            b.decode("utf8")
        except UnicodeDecodeError:
            ok = False
        lengths.append(len(b))
        stats["draws"] += 1
        stats["duplicates"] += int(b in used)
        stats["empty"] += int(not b)
        stats["match"] += int(b in seen)
        stats["utf8"] += int(ok)
        stats["stopped"] += int(done)
        stats["valid_stopped"] += int(done and ok)
        stats["stopped_match"] += int(done and b in seen)
        used.add(b)
    return dict(stats,mean_bytes=float(np.mean(lengths)),median_bytes=float(np.median(lengths)))
