"""One private English request on stdin. Diagnostic four-domain proposals only."""
import argparse
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import numpy as np

from ..standalone_20261228.hcsn import DOMAINS,Model,encode,dct_modes
from .identity import WIDTHS,pack,unpack_sparse,variants,require
from .predict import NAMES,check,physical,decision
from .static_edit import install


def addresses(text,words):
    require(0<len(text)<=4096,'use 1..4096 characters')
    tokens = tuple(re.findall('[a-z0-9]+',text.casefold()))
    mapping = {tuple(phrase.split()):i for i,phrase in enumerate(words)}
    largest = max(map(len,mapping))
    return tuple(sorted({(mapping[tokens[i:j]],3*i//len(tokens))
                         for i in range(len(tokens)) for j in range(i+1,min(len(tokens),i+largest)+1)
                         if tokens[i:j] in mapping}))


def route(text,models,edits,size,width=40,native=False,static=False):
    lex = edits/'sem_replay'/'lexicon.npz'
    check(lex,'lexicon')
    with np.load(lex,allow_pickle=False) as z:
        words,writes = z['vocab'].tolist(),z['edits']
    seq = addresses(text,words)
    require(not (static and native),'select a static drive or native gate')
    if static:
        model,weights,_ = install(models,edits,size,words,writes)
        code = pack(seq,weights,width,'sparse')
        decoded,raw = unpack_sparse(code,weights)
        names = ('rewritten_drive',)
        traces = [raw]
    else:
        model = Model(models,edits,size,'first')
        weights,meta = physical(model,words,writes)
        code = pack(seq,weights,width,'sparse')
        decoded,_ = unpack_sparse(code,weights)
        names = NAMES
        traces = list(variants(code,weights,meta))
        if native:
            from .check_hia import Gate
            with tempfile.TemporaryDirectory() as folder:
                gate = Gate(Path(folder))
                _,data = gate.invoke(code,gate.table(weights,meta),weights)
                require(np.array_equal(traces[1],data),'native decision evidence mismatch')
                traces[1] = data
    v = np.clip(np.stack(traces),-1,1)
    x = encode(np.concatenate((v,v!=0,np.zeros_like(v),np.ones_like(v)),axis=2))
    h,_,_ = model.forward(x)
    basis = dct_modes(model.width,range(32,40))
    readout = ((.36*basis[:4]+.64*basis[4:])*(8/math.sqrt(model.width))).astype('<f4')
    scores = h[:,-1]@readout.T
    require(np.isfinite(scores).all(),'nonfinite score')
    choices = decision(scores)
    choices[~np.any(v,axis=(1,2))] = 0
    return dict(**model.receipt(),native=bool(native and decoded is not None),
                timed_addresses=len(seq),width=width,overflow=decoded is None,
                proposals={name:DOMAINS[int(k)] for name,k in zip(names,choices,strict=True)})


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('models','edits'):
        ap.add_argument(key,type=Path)
    ap.add_argument('size',choices=('0.1B','0.5B','1B'))
    ap.add_argument('--width',type=int,choices=WIDTHS,default=40)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument('--native',action='store_true')
    mode.add_argument('--static',action='store_true')
    opt = ap.parse_args()
    print(json.dumps(route(sys.stdin.read(4097),**vars(opt)),sort_keys=True,allow_nan=False))
