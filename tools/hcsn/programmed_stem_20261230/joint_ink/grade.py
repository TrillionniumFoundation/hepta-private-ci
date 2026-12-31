"""Last stage. Only aggregates leave this process."""
from pathlib import Path
import json,sys
import numpy as np
from source import collect,digest,need
from predict import signature,verify
from replay import indices
from summary import overview,decisions,trio


def score(archive,target):
    verify()
    ref=json.loads((target/'PREDICT.json').read_bytes())
    with np.load(target/'predictions.npz',allow_pickle=False) as file:
        scores=dict(file)
    need(signature(scores)==ref['predictions'])
    live=(target/'touch.json').read_bytes()
    touch=json.loads(live)
    _,groups,y,info=collect(archive,'tes')
    need(info['plain']==ref['inputs']['plain'])
    out=dict(inputs=info)
    for tag in ('complete','prefix'):
        branches={k.removeprefix(tag+'_'):v for k,v in scores.items() if k.startswith(tag+'_')}
        out[tag]=overview(branches,y,groups)
    idx=indices(len(y))
    raw,gate=np.array(touch.pop('rows')).T
    plain=decisions('guard',scores['complete_guard'])[idx]
    out['browser']=dict(**touch,n=len(idx),injected=trio(raw,y[idx]),
                      touch_estimate=trio(gate,y[idx]),source_estimate=trio(plain,y[idx]),
                      disagrees_raw=int(np.sum(gate!=plain)),extra_ui_reject=int(np.sum(raw!=gate)),
                      committed_then_withdrawn=int(np.sum(raw>=0)),receipt=digest(live))
    return out


if __name__=='__main__':
    print(json.dumps(score(*map(Path,sys.argv[1:3])),sort_keys=True,indent=1))
