"""Offline label-collision counts only. Emits no classifier or label lookup."""
import argparse
from collections import Counter, defaultdict
from functools import reduce
from itertools import product
import json
from operator import and_
from pathlib import Path
import re
import sys

import numpy as np

D = Path(__file__).resolve().parent
if not (D/'language_cell.py').is_file():
    D = Path.cwd()
sys.path[:0] = [str(D), str(D.parents[2])]
import language_cell as lang


def groups(obs, targets):
    cells = defaultdict(Counter)
    for key, label in zip(obs, targets, strict=True):
        cells[key][label] += 1
    conflicts = [c for c in cells.values() if len(c)>1]
    return dict(unique=len(cells), mixed=len(conflicts), rows_in_mixed=sum(c.total() for c in conflicts),
                ceiling=sum(max(c.values()) for c in cells.values()))


def simultaneous(obs, labels, positional):
    # A bit is 1 iff this pair could still be correct. A label absent at
    # a given key is weakly dominated by any observed label at that key.
    cells = defaultdict(lambda:defaultdict(int))
    for i,(key,label) in enumerate(zip(obs,labels,strict=True)):
        cells[(i%2 if positional else 0,key)][label] |= 1 << (i//2)
    all_bits = (1 << (len(labels)//2))-1
    choices = []
    for c in cells.values():
        if len(c)>1:
            masks = []
            for chosen in c:
                mask = all_bits
                for label,wrong in c.items():
                    if label != chosen:
                        mask &= ~wrong
                masks.append(mask)
            choices.append(masks)
    return max(reduce(and_,row,all_bits).bit_count() for row in product(*choices))


def pair(x):
    return list(zip(x[::2],x[1::2],strict=True))


def keys(a):
    return [row.tobytes() for row in np.asarray(a,dtype='<i2')]


def run(src):
    lines = lang.fixture(src/'seq.in')
    lex, w = lang.lexicon()
    if len(lines)!=700 or len(lex)!=257 or lang.sha(w.tobytes()) != (
            '17141cad3c9e4b9b66320d5bd1d52d5f5d9f776fc229c0973037d65486a19acc'):
        raise ValueError('changed protocol')
    tokens = [tuple(re.findall(r'[a-z0-9]+',s.casefold())) for s in lines]
    lookup = {k:i for i,k in enumerate(lex)}
    longest = max(map(len,lex))
    hits = np.zeros((700,2,len(lex)),dtype='<i4')
    for i,row in enumerate(tokens):
        for a in range(len(row)):
            for b in range(a+1,min(a+longest,len(row))+1):
                j = lookup.get(row[a:b])
                if j is not None:
                    hits[i,int(2*a>=len(row)),j] = 1
    uncapped = hits@w.astype('<i4')
    raw = np.minimum(uncapped,31)
    events,_ = lang.encode(lines,lex,w)
    if not np.array_equal(raw,events[:,:,:14]*32):
        raise ArithmeticError('different lexical symbols')
    aggregate = raw.sum(1)
    scores = aggregate[:,:7]+aggregate[:,7:]
    pred = lang.argmax(scores)
    # Gold is introduced only after constructing the frozen observations.
    y = [lang.NAMES.index(s) for s in lang.fixture(src/'label')]
    rows = {'text':lines,'tokens':tokens,'hits':keys(hits),'uncapped':keys(uncapped),
            'raw28':keys(raw),'aggregate14':keys(aggregate),'scores7':keys(scores),
            'winner':pred.tolist()}
    single = {k:groups(v,y) for k,v in rows.items()}
    ordered = {}
    for k,mat in [('raw28',raw),('aggregate14',aggregate),('scores7',scores),('winner',None)]:
        v = rows[k]
        both = pair(v)
        ordered[k] = dict(first=groups(v[::2],y[::2]),last=groups(v[1::2],y[1::2]),
            first_only_for_pair=groups(v[::2],pair(y)),last_only_for_pair=groups(v[1::2],pair(y)),
            joint=groups(both,pair(y)),unordered=groups([tuple(sorted(z)) for z in both],pair(y)),
            combined_sum=groups(keys(mat[::2]+mat[1::2]),pair(y)) if mat is not None else None,
            shared_both=simultaneous(v,y,False),positional_both=simultaneous(v,y,True))
    right = (pred==np.array(y)).reshape(-1,2)
    actual = dict(total=int(right.sum()),first=int(right[:,0].sum()),last=int(right[:,1].sum()),
                  both=int(right.all(axis=1).sum()))
    if actual != dict(total=639,first=313,last=326,both=292):
        raise ArithmeticError('changed baseline')
    return dict(source=lang.SRC, blobs=lang.GIT, rows=len(y), pairs=len(y)//2,
                fixed_rule=actual, single=single, ordered=ordered)


if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('source',type=Path,nargs='?',default=D.parents[2]/'fixtures-snips')
    print(json.dumps(run(ap.parse_args().source),ensure_ascii=False,indent=2))
