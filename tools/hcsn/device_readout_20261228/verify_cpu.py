"""Independent use of the delivered checkpoint reader on the device test inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from ..standalone_20261228 import hcsn
from . import emit,device,package


def main(models,edits,panel,size):
    inputs=package.pins(models,edits/'drive',panel,size)
    model=hcsn.Model(models,edits,size,'first')
    x,legal=device.panel_input(inputs['outcomes'])
    hidden,heads,state=model.forward(x)
    observations,answers=model.decode(np.arange(733))
    actions=hcsn.proposals(heads,legal)
    labels=np.argmin(np.abs(observations[...,None]-hcsn.levels()),axis=-1).astype('u1')
    ref=dict(**heads,h=hidden,state=state,codes=observations)
    results,_=device.run(inputs,None,device=False)
    diffs=device.compare(ref,results,legal)
    if not diffs['passed']:
        raise AssertionError(diffs)
    return dict(size=size,heads=emit.HEADS,input_digest=emit.dig(x),
                panel=sha256(panel.read_bytes()).hexdigest(),reference=diffs,
                labels=emit.dig(labels),actions=emit.dig(actions.astype('u1')),
                count=int(model.counts['parameter_scalars']),facts=inputs['facts'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ['models','edits','panel']:
        p.add_argument(name,type=Path)
    p.add_argument('sizes',nargs='+',choices=emit.SIZES)
    args=p.parse_args()
    for size in args.sizes:
        print(json.dumps(main(args.models,args.edits,args.panel,size),allow_nan=False),flush=True)
