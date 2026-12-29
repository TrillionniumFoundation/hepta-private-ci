"""Separate structural input refusal and numerical referral from score-preservation claims."""
import argparse
from pathlib import Path
import json
import numpy as np
from research.hcsn_motion2_20261228.replay2 import signals
if __package__:
    from .runtime import signal,Refused
    from .check import load
    from .fusion import Q
else:
    from runtime import signal,Refused
    from check import load
    from fusion import Q


def counts(known,words,positive):
    sorted_words = np.sort(words,axis=1)
    clear = (sorted_words[:,-1]-sorted_words[:,-2])/Q>1.e-4
    if positive:
        clear &= sorted_words[:,-1]/Q>1.e-4
    return dict(n=len(clear),outside=int((~known).sum()),referral=int((known&~clear).sum()),
                candidates=int((known&clear).sum()))


def evaluate(bank,previous,recent):
    parts,_,scores = load(bank,previous,recent)
    result = dict(intent=counts(np.any(parts[0]!=0,axis=1),scores[0],True))
    start = 0
    for name,folder in [('train',recent),('test',previous)]:
        x = signals(folder,name)
        valid = np.ones(len(x),dtype=bool)
        for i,v in enumerate(x):
            try:
                signal(v)
            except Refused:
                valid[i] = False
        stop = start+len(x)
        result[name] = {label:counts(valid,s[start:stop],False)
                        for label,s in zip(['motion1','motion2'],scores[1:])}
        start = stop
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ['bank','previous','recent']:
        p.add_argument(name,type=Path)
    args = p.parse_args()
    print(json.dumps(evaluate(args.bank,args.previous,args.recent),indent=2,sort_keys=True))
