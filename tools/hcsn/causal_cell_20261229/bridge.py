"""Read-only seven-family bridge for the sealed causal stem, offline only."""
import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import numpy as np

ROOT=Path(__file__).resolve().parent.parent/'causal_stem_20261229'
sys.path.insert(0,str(ROOT))
from infer import verified_model
from native import Native
from shadow import Readout, events, channels
from stem import SIZES, HEADS, Q, check, digest

SEAL='29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2'
# CellFamilyV1 in codex-rs/hepta-neuron/src/cell_role.rs @380dc7fa.
FAMILIES = ('PERC','MEM','PRED','CTRL','ACT','VERIFY','LEARN')
SPEC = (('Representation',),('MemoryRead',),('Predictor',),
        ('Value','Decision','Planner','Router'),('ActionProposal',),
        ('Evaluator',),('Plasticity',))
BINDINGS = frozenset((name,role) for name,roles in zip(FAMILIES,SPEC,strict=True)
                     for role in roles+('Communication',))
ROLES = sorted({r for f,r in BINDINGS})


def verify_sources(size):
    p=ROOT/'RELEASE.json'
    check(hashlib.sha256(p.read_bytes()).hexdigest()==SEAL,'unrecognized release')
    pinned=json.loads(p.read_bytes())['files']
    for leaf in ('stem.py','shadow.py','native.py','infer.py','q24_renewal.hepta',
                 'protected.py','program.py',f'results/{size}/weights.npz',
                 f'results/{size}/manifest.json',f'results/{size}/ci_prior.npz'):
        raw=(ROOT/leaf).read_bytes()
        check(pinned[leaf]==[len(raw),hashlib.sha256(raw).hexdigest()],'source mismatch')


@dataclass(frozen=True)
class Frame:
    binding: tuple
    heads: tuple

    @classmethod
    def capture(cls,row,binding,physical=HEADS):
        check(tuple(physical)==('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN'),
              'wrong physical order')
        check(row.shape==(7,4) and row.dtype==np.int64 and
              row.min()>=-8*Q and row.max()<=8*Q,'invalid output')
        return cls(binding,tuple(tuple(map(int,row[physical.index(f)])) for f in FAMILIES))

    def read(self,family,role,expected):
        check(expected==self.binding and (family,role) in BINDINGS,'unbound role or frame')
        return self.heads[FAMILIES.index(family)]


def rejected(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('accepted wrong binding')


def evaluate(size,op,heads):
    verify_sources(size)
    model=verified_model(size)
    prior=verified_model(size,'ci')
    x=events()
    # One shared trajectory. A competing PRED row reads the same features.
    history,state=model.run(x,native=op)
    state_hash=digest(state)
    y=heads(history[0],model.head)
    changed=heads(history[0],prior.head)
    check(np.flatnonzero(np.any(y!=changed,axis=0)).tolist()==[8],'cross-output effect')
    check(not np.array_equal(y[:,4],y[:,5]),'uninformative role comparison')
    output=[]
    for i,row in enumerate(y):
        binding=(SEAL,size,1,i,digest(x[0,:i+1]),digest(model.head))
        frame=Frame.capture(row,binding)
        rejected(lambda: Frame.capture(row,binding,FAMILIES))
        rejected(lambda: frame.read('ACT','ActionProposal',binding[:2]+(2,)+binding[3:]))
        rejected(lambda: frame.read('PRED','Predictor',binding[:-1]+(digest(prior.head),)))
        accepted=denied=0
        for slot,physical in enumerate((0,1,2,3,5,4,6)):
            family=FAMILIES[slot]
            for role in ROLES:
                if (family,role) not in BINDINGS:
                    rejected(lambda: frame.read(family,role,binding))
                    denied+=1
                else:
                    got=frame.read(family,role,binding)
                    check(got==tuple(row[physical]),'cross-family read')
                    accepted+=1
        check(accepted==17 and denied==60,'role count')
        output.append(dict(binding=list(binding),slots=frame.heads,accepted=accepted,denied=denied))
    check(digest(state)==state_hash and op.report['pairs']==model.layers*model.d*4,
          'unexpected state advancement')
    stream=y.copy()
    stream[2:]=changed[2:]
    channel=channels(stream,np.zeros(8,dtype=np.int64))
    check(channel[2]['prediction']==channels(y,np.zeros(8,dtype=np.int64))[2]['prediction']
          and channel[3]['prediction']!=channels(y,np.zeros(8,dtype=np.int64))[3]['prediction'],
          'forecast causality')
    # This profile has no input bias and interleaves a bias with each head row.
    body=4*(32*model.d+4*model.layers*model.d*(model.d+1))
    offset=body+8*(model.d+1)*4
    stop=offset+4*(model.d+1)
    weights=json.loads((ROOT/f'results/{size}/manifest.json').read_bytes())
    check(body+model.head.nbytes==weights['bytes'],'wrong byte layout')
    check(np.array_equal(np.delete(prior.head,8,axis=0),np.delete(model.head,8,axis=0)),
          'unexpected patch shape')
    return dict(size=size,authority='DENY_ALL',frame_order=FAMILIES,physical_order=HEADS,
         frames=output,state=state_hash,channels=channel,trajectory_count=1,
         base_seven_heads=digest(model.head),edited_seven_heads=digest(prior.head),
         first_pred_byte_interval=[offset,stop],changed_pred_row=digest(prior.head[8]),
         result='offline only',hia=op.report,projection=heads.report)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('sizes',nargs='+',choices=SIZES)
    args=ap.parse_args()
    report={}
    for name in args.sizes:
        with tempfile.TemporaryDirectory() as directory:
            report[name]=evaluate(name,Native(directory),Readout(directory))
    print(json.dumps(report,indent=2,allow_nan=False))
