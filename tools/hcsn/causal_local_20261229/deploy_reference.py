"""Standalone offline reader for the published three-slot field. No effects."""
import argparse
import json
from pathlib import Path
import numpy as np
from isolated import isolated
from batches import HERE, contract, model, verify


def read_weights(path):
    # These file identities identify the matching local snapshot only.
    record=json.loads((path/'results.json').read_bytes())
    if model.sha(path/'fields.npz')!=record['files']['fields.npz']:
        raise ValueError('wrong field archive')
    with np.load(path/'fields.npz',allow_pickle=False) as data:
        expected=(model.targets(contract.TARGETS)-
                  model.targets(contract.WEIGHT[contract.FOCUS])).astype(np.float32).T
        columns=data['columns']
        if columns.dtype!=np.float32 or not np.array_equal(columns,expected):
            raise ValueError('invalid semantic patch')
        return columns


def run(seq):
    verify()
    x,lens=model.inputs([seq])
    m,w=model.load_model('0.1B')
    h=m.run(x)[0]
    raw=h@w.T
    routes=contract.slots([seq])
    columns=read_weights(HERE/'results')
    def op(coef,b,a,layer,tick):
        return model.step(coef,b,a)
    base,_,_,active,_=isolated(raw,routes,w,columns,op)
    return dict(semantic_indices=seq, slots=routes[0].tolist(),
                base=base[0].tolist(), isolated=active[0].tolist(),
                actions=0, authority='DENY_ALL')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('concepts',type=int,nargs='+')
    print(json.dumps(run(parser.parse_args().concepts),allow_nan=False,indent=2))
