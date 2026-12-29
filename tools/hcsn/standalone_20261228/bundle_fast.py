"""Build an offline numerical runner from this checkout, without a runtime checkout."""
import argparse
import ast
from hashlib import sha256
import json
from pathlib import Path
import shutil


def select(src, identifiers):
    code = src.read_text()
    tree = ast.parse(code)
    out = []
    for name in identifiers:
        item, = [node for node in tree.body if isinstance(node,(ast.FunctionDef,ast.ClassDef))
                 and node.name==name]
        if name=='Engine':
            # A restored field does not need access to original dense tensors.
            item.body = [node for node in item.body if getattr(node,'name',None)!='__init__']
        out.append(ast.unparse(item))
    return '\n\n'.join(out)


BOOT = '''"""Offline structural evaluation. Never grants access or executes proposed actions."""
import argparse
from fractions import Fraction
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import re
from types import SimpleNamespace

import numpy as np
from scipy.fft import dct, idct
import hcsn

Q = 1<<24
AMPLITUDE = .4
CONTRAST = .7285917876150405
FAST,SLOW = .91,.135
FAMILIES = hcsn.HEADS
ALPHABET = hcsn.VALUES
DRIVE = np.array([-1.,-.5,0.,.25,.5,.75,1.],dtype='<f4')*.4
SCHEMA = "renewal.folded.first.v1"
NAMES = ("drive","time","gate")
HERE = Path(__file__).resolve().parent/'factorized'

def config_for(size):
    d,l = {'0.1B':(1024,24),'0.5B':(2048,30),'1B':(2560,38)}[size]
    return SimpleNamespace(width=d,layers=l,rms_eps=1.e-6,effective_residual_scale=1/math.sqrt(l))
'''

CLI = '''
def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("size",choices=tuple(PINS),nargs='?',default='0.1B')
    p.add_argument("--base",action="store_true")
    q = p.add_mutually_exclusive_group()
    q.add_argument("--events",type=Path)
    q.add_argument("--text",action="append")
    q.add_argument("--keys",type=int,nargs='+')
    a = p.parse_args()
    if a.base and a.text:
        p.error('--text requires the edited version')
    model = read((HERE/(a.size+'.npz')).read_bytes(),a.size,not a.base,PACKED[a.size])
    if a.text:
        result = route(model,HERE/(a.size+'.json'),a.text)
        result["domains"] = [hcsn.DOMAINS[i] for i in result["choices"]]
    elif a.keys:
        raw,decoded,_ = model.probe(np.asarray(a.keys))
        result = dict(keys=a.keys,response=raw.tolist(),values=decoded.tolist())
    else:
        events = hcsn.DEMO if a.events is None else json.loads(a.events.read_bytes())
        x = hcsn.event_features(events)
        h,y,terminal = model.forward(x)
        denied = deferrals(y['ACT'],y['VERIFY'],x[:,:,12:16]>0)[0]
        action = hcsn.proposals(y,x[:,:,12:16])[0].tolist()
        result = dict(proposal=[None if defer else k for k,defer in zip(action,denied)],
                      margin_deferred=np.flatnonzero(denied).tolist(),
                      signals={k:v[0].tolist() for k,v in y.items()},
                      state_scalars=np.asarray(terminal).size,hidden_width=h.shape[2])
    print(json.dumps(dict(size=a.size,identity=model.identity,approximate=True,
                          research_only=True,executes_actions=False,output=result),
                     ensure_ascii=False,allow_nan=False))

if __name__=='__main__':
    main()
'''


def build(packed,drives,destination):
    root = Path(__file__).resolve().parents[3]
    base = root/'tools/hcsn'
    research = root/'research'
    def ledger(file):
        return {r['size']:r for r in map(json.loads,file.read_text().splitlines())}
    pins = ledger(research/'hcsn_internal_edit_20261228/build.jsonl')
    physical = ledger(research/'hcsn_factorized_20261228/pins.jsonl')
    code = [BOOT, 'PINS = '+repr(pins), 'PACKED = '+repr(physical)]
    blocks = {
        'renewal_evidence_20261228/runtime':['coefficients','scan','linear'],
        'renewal_evidence_20261228/spectral':['columns'],
        'projection40_20261228/encoder':['require','quantize','heads'],
        'internal_edit_20261228/infer':['levels'],
        'internal_edit_20261228/route':['matches','extract','classify'],
        'factorized_20261228/engine':['need','digest','permutations','permuted','dct_modes','Engine'],
        'factorized_20261228/archive':['read'],
        'factorized_20261228/margin':['ambiguous','deferrals'],
        'factorized_20261228/run':['route'],
    }
    for name,items in blocks.items():
        code += ['# '+name+'.py',select(base/(name+'.py'),items)]
    output = '\n\n'.join(code+[CLI])
    compile(output,'hcsn_fast.py','exec')
    assets = destination/'factorized'
    assets.mkdir(parents=True,exist_ok=False)
    for size,pin in physical.items():
        file = packed/(size+'.npz')
        if sha256(file.read_bytes()).hexdigest()!=pin['artifact_sha256']:
            raise ValueError('factorized payload mismatch')
        words = drives/size/'body.json'
        if sha256(words.read_bytes()).hexdigest()!=pin['edit']:
            raise ValueError('address vocabulary mismatch')
        shutil.copyfile(file,assets/file.name)
        shutil.copyfile(words,assets/(size+'.json'))
    shutil.copyfile(Path(__file__).with_name('hcsn.py'),destination/'hcsn.py')
    (destination/'hcsn_fast.py').write_text(output)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('packed','drives','destination'):
        parser.add_argument(name,type=Path)
    a = parser.parse_args()
    build(a.packed,a.drives,a.destination)
