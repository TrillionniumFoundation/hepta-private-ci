"""Development only. Whole waveforms, isolated tokens and fixed acoustic controls."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import numpy as np
from cards import HERE,organ,deck,phrase
from listen import Listener,perturbed


def baseline():
    return organ.open_signal(organ.encode())


def tokens(head,listener):
    return [listener.decode(np.pad(head.utter(k),3200),'wide',16000) for k in range(14)]


def sentences(head,listener,db=None):
    rows=[]
    for i,(wire,t) in enumerate(deck(False)):
        w=head.emit(wire).pcm
        if db:
            w=perturb(w,db,i)
        rows.append(listener.decode(w,'wide',16000))
    return rows


def perturb(w,db,i=0):
    # The same deterministic air flow for every utterance. No sample-specific encoding.
    n=np.random.default_rng(2758).normal(size=len(w))
    z=np.linalg.norm(w)/np.linalg.norm(n)*10**(-db/20)
    return np.rint(w+z*n).clip(-32768,32767).astype('<i2')


def run():
    with TemporaryDirectory(dir=HERE/'.scratch') as folder:
        listener=Listener(folder)
        h=baseline()
        results=dict(initial=tokens(h,listener),ref=[phrase(t) for _,t in deck(False)])
        for name,gap,delay,db in [('base',2,3,None),('rest',5,6,None),
                                  ('floor',2,3,34),('both',5,6,34),('soft',5,6,22)]:
            h.gap,h.word_gap=gap,delay
            results[name]=sentences(h,listener,db)
        return results
