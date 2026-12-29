"""Re-check the diagnostic rule with full parent models and internally decoded values."""
import argparse
import json
import math
from pathlib import Path
import numpy as np

from ..standalone_20261228.hcsn import Model,dct_modes,encode,hash_array
from .review import Phrases,take,focus,generate,decision,compare,clock,metrics,require,SIZES


def verify(size,prepared,models,edits):
    m = Model(models,edits,size,'first')
    n = len(m.vocab)
    _,words = m.decode(np.arange(n+32))
    require(hash_array(words[:n])==m.lexicon_digest and not np.any(words[n:]),'drive mismatch')
    dictionary = Phrases(m.vocab,words[:n])
    samples = take(prepared,'requests')
    trials = list(generate())
    sections = {'history':samples}
    for kind in ('explicit','paraphrase','negative'):
        sections[kind] = [text for typ,_,text,_ in trials if typ==kind]
    observations = {}
    for kind,items in sections.items():
        observations[kind] = dictionary.encode(items)[0]
        observations[kind+'_focus'] = dictionary.encode([focus(s)[0] for s in items])[0]
    observations['longest'] = dictionary.encode(samples,reduce=True)[0]
    rows = np.clip(np.concatenate(list(observations.values())),-1,1)
    unique,inv = np.unique(rows,axis=0,return_inverse=True)
    inv = inv.reshape(-1)
    x = encode(np.concatenate((unique,unique!=0,np.zeros_like(unique),np.ones_like(unique)),axis=2))
    basis = dct_modes(m.width,range(32,40))
    readout = ((.36*basis[:4]+.64*basis[4:])*(8/math.sqrt(m.width))).astype('<f4')
    h,_,_ = m.forward(x)
    values = h[:,-1]@readout.T
    outputs = decision(values)
    compact = decision(clock(unique))
    text_preds = {}
    ptr = 0
    for name,raw in observations.items():
        selection = inv[ptr:ptr+len(raw)]
        text_preds[name] = outputs[selection]
        ptr += len(raw)
    require(ptr==len(inv),'mismatched output count')
    labels = {'history':np.array(take(prepared,'gold'))}
    for kind in sections:
        if kind!='history':
            labels[kind] = np.array([label for typ,_,_,label in trials if typ==kind])
    comparison = {}
    for kind,truth in labels.items():
        base = text_preds[kind]
        comparison[kind] = dict(original=metrics(truth,base),
                                update=compare(truth,base,text_preds[kind+'_focus']))
    comparison['longest'] = compare(labels['history'],text_preds['history'],text_preds['longest'])
    return dict(**m.receipt(),queries=len(inv),addresses=n,empty_addresses=32,
            unique_four_step_patterns=len(x),positions=4*len(x),
            compact_pattern_flips=int((outputs!=compact).sum()),
            compact_request_flips=int((outputs[inv]!=compact[inv]).sum()),
            counterfactual=comparison)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prepared','models','edits'):
        p.add_argument(n,type=Path)
    p.add_argument('sizes',nargs='+',choices=SIZES)
    a = p.parse_args()
    for s in a.sizes:
        print(json.dumps(verify(s,a.prepared,a.models,a.edits),
                         sort_keys=True,allow_nan=False),flush=True)
