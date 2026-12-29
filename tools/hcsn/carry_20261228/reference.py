"""Build portable regression receipts from the earlier physical 208-tensor model."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from tools.hcsn.intent77_20261228.field import features
from tools.hcsn.device_readout_20261228.emit import basis,dig
from tools.hcsn.standalone_20261228 import hcsn
from tools.hcsn.retain_20261228.protocol import operations,Dictionary

EXAMPLES=['Where is my new card?','Is there a fee to withdraw cash?',
          'My contactless card stopped working.','cash machine','unknown_example_qzx']


def run(args):
    sys.path.insert(0,str(args.duplex))
    from weights import Model,Bank
    from phase import run_body
    memory=json.loads((args.report/'MEMORY.json').read_bytes())
    c=basis(1024)
    index={r['revision']:r for r in memory['checks']}
    receipts={}
    x=features(EXAMPLES)
    events=hcsn.event_features(hcsn.DEMO)
    oracle=Dictionary()
    stages=iter(operations())
    with Model(args) as m:
        m.full_hash()
        b=Bank(m,c,None)
        for rev in [0,240,480,720,960,964,966,968]:
            while sum(oracle.revisions)<rev:
                _,s,k,action,v=next(stages)
                oracle.put(s,k,action,v)
            b.restore_readonly(args.states/f'{rev}.bin',index[rev])
            receipt={k:index[rev][k] for k in ('model','integers','weight','time','rows')}
            receipt['slot_values']=dig(np.asarray(oracle.full(),dtype='u1'))
            if rev in [0,968]:
                if m.full_hash()!=receipt['model']:
                    raise ValueError('physical identity')
                h,heads,state=m.forward(events)
                terminal=np.asarray(state)
                receipt['events']=dict(hidden=dig(h),heads={k:dig(v) for k,v in heads.items()},
                    terminal=dig(terminal),values={k:v.tolist() for k,v in heads.items()})
                values,info=run_body(m,c,x,True)
                receipt['intent']=dict(layers=info['layers'],scores=dig(values),
                    choices=values.argmax(axis=1).tolist(),features=dig(x))
            receipts[rev]=receipt
    return dict(source=memory['base'],examples=EXAMPLES,stages=receipts,
                hia=memory['hia']['core_sha256'],transitions=memory['transitions'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('duplex','report','models','installed','interior','patch','states'):
        p.add_argument(key,type=Path)
    print(json.dumps(run(p.parse_args()),sort_keys=True,indent=2,allow_nan=False))
