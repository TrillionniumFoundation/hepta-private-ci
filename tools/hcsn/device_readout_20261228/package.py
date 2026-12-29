"""Prepare one inspectable Python job. No device is touched during this step."""
import argparse
import base64
import inspect
import json
from pathlib import Path
import zlib

import numpy as np

from . import device,emit
from ..standalone_20261228 import hcsn


def pins(models,edits,panel,size):
    parent,drive,factor = hcsn.PINS[size]
    m = json.loads(hcsn.pinned(models/size/'manifest.json',parent))
    d = json.loads(hcsn.pinned(edits/size/'body.json',drive))
    f = edits/size/'factors.npy'
    hcsn.pinned(f,factor)
    a = np.load(f,allow_pickle=False)
    base = {t['name']:t['payload_sha256'] for t in m['tensors']}
    after = {r['block']:r['post'] for r in d['edited']}
    outcomes = [s['y'][:16] for s in json.loads(panel.read_bytes())[:8]]
    x,_ = device.panel_input(outcomes)
    return dict(size=size,factor=base64.b64encode(zlib.compress(a.tobytes(),9)).decode(),
                factor_digest=d['factors_sha256'],inputs=emit.dig(x),outcomes=outcomes,
                facts=dict(base=emit.aggregate(base),drives=emit.aggregate(after),
                           parameters=m['counts']['parameter_scalars'],tensors=len(base),
                           layers=len(after),first=after['blocks.0.drive.weight']))


def package(info):
    out = [inspect.getsource(emit)]
    for func in [hcsn.encode,hcsn.normalize,hcsn.proposals,hcsn.renewal,hcsn.levels]:
        out.append(inspect.getsource(func))
    out.append(inspect.getsource(device))
    cu = Path(__file__).with_name('forward.cu').read_text()
    out.append('pins = '+repr(info))
    out.append('cu = '+repr(cu))
    out.append('print(json.dumps(run(pins,cu),allow_nan=False),flush=True)')
    return '\n'.join(out)+'\n'


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ['models','edits','panel','output']:
        p.add_argument(name,type=Path)
    p.add_argument('sizes',nargs='+',choices=emit.SIZES)
    args = p.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for size in args.sizes:
        sig = pins(args.models,args.edits,args.panel,size)
        code = package(sig)
        compile(code,'device_job','exec')
        path = args.output/(size+'.py')
        path.write_text(code)
        print(path,len(code),sig['facts']['base'])
