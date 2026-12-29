"""No labels, raw requests or per-pattern frequencies. Do not publish output archives."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import numpy as np

from ..standalone_20261228.hcsn import Model,dct_modes,encode,hash_array
from ..representation_20261228.review import decision,clock
from .identity import N,WIDTHS,CODECS,timed,evidence,require,pack,head,authored,variants,unpack_sparse

NAMES = ('base','routed','aggregate','static')
PINS = {'patterns':'d3e394604ec596f397f096d162ea7b84cd2e940ebf43163f90a7ee316ce744c0',
        'lexicon':'2c60652bc8702579929a92fe8bb10300772c1af303debdc96756ed0cfbe603bb'}


def check(path,key):
    require(sha256(path.read_bytes()).hexdigest()==PINS[key],key+' integrity')


def inputs(patterns,edits):
    check(patterns,'patterns')
    events = tuple(timed(row) for row in json.loads(patterns.read_bytes()))
    require(len(events)==1598 and tuple(sorted(set(events)))==events,'support pattern order')
    lex = edits/'sem_replay'/'lexicon.npz'
    check(lex,'lexicon')
    with np.load(lex,allow_pickle=False) as z:
        words,writes = z['vocab'].tolist(),z['edits']
    return events,words,writes


def physical(model,words,writes):
    _,obs = model.decode(np.arange(N+32))
    weights = obs[:N]
    require(model.vocab==words and hash_array(weights)==model.lexicon_digest
            and not np.any(obs[N:]),'physical identity mismatch')
    return weights,authored(words,writes,weights)


def encode_all(events,weights,meta):
    archive = {}
    fields = {}
    original = np.stack([evidence(row,weights) for row in events])
    for width in WIDTHS:
        for method in CODECS:
            codes = np.stack([pack(row,weights,width,method) for row in events])
            require(np.array_equal(np.stack([head(z) for z in codes]),original),'evidence mismatch')
            archive[method+str(width)] = codes
        for row,code in zip(events,codes,strict=True):
            decoded,_ = unpack_sparse(code,weights)
            require(decoded==(row if len(row)<=width-12 else None),'sparse mismatch')
        by_method = np.asarray([variants(z,weights,meta) for z in codes])
        require(np.array_equal(by_method[:,0],original),'unchanged sum')
        for i,tag in enumerate(NAMES):
            fields[tag+str(width)] = by_method[:,i]
    archive['original'] = original
    return archive,fields


def predict(size,patterns,models,edits,destination):
    events,words,writes = inputs(patterns,edits)
    model = Model(models,edits,size,'first')
    weights,meta = physical(model,words,writes)
    archive,fields = encode_all(events,weights,meta)
    union,expand = np.unique(np.clip(np.concatenate(list(fields.values())),-1,1),
                             axis=0,return_inverse=True)
    x = encode(np.concatenate((union,union!=0,np.zeros_like(union),np.ones_like(union)),axis=2))
    basis = dct_modes(model.width,range(32,40))
    readout = ((.36*basis[:4]+.64*basis[4:])*(8/math.sqrt(model.width))).astype('<f4')
    h,_,_ = model.forward(x)
    scores = h[:,-1]@readout.T
    require(np.isfinite(scores).all(),'bad score')
    dense,compact = decision(scores),decision(clock(union))
    for label,idx in zip(fields,expand.reshape(len(fields),len(events)),strict=True):
        archive[label] = dense[idx]
        archive['compact_'+label] = compact[idx]
        archive['changed_input_'+label] = (fields[label]!=archive['original']).any(axis=(1,2))
        archive['changed_signal_'+label] = (np.clip(fields[label],-1,1)!=
                                           np.clip(archive['original'],-1,1)).any(axis=(1,2))
    count,gates = 0,0
    for i in np.flatnonzero(meta[1].any(axis=1)):
        count += 1
        gates += int(meta[1][i].sum())
    receipt = dict(**model.receipt(),addresses=N,empty_addresses=32,
                   weak_unigrams=count,eligible_coefficients=gates,patterns=len(events),
                   max_terms=max(map(len,events)),signals=len(x),positions=4*len(x),
                   compact_signal_flips=int(np.sum(dense!=compact)),
                   readout_sha256=hash_array(readout),decoded_sha256=hash_array(weights))
    archive['receipt'] = np.array(json.dumps(receipt,sort_keys=True))
    with destination.open('xb') as out:
        np.savez_compressed(out,**archive)
    return receipt


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('patterns','models','edits','destination'):
        p.add_argument(n,type=Path)
    p.add_argument('sizes',nargs='+',choices=('0.1B','0.5B','1B'))
    a = p.parse_args()
    a.destination.mkdir(mode=0o700)
    for item in a.sizes:
        path = a.destination/(item+'.npz')
        print(json.dumps(predict(item,a.patterns,a.models,a.edits,path),sort_keys=True),flush=True)
