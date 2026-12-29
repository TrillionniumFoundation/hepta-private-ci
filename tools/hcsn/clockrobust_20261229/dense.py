"""Direct full 208-tensor evaluation for the primary positive drift."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import resource
import tempfile
from time import perf_counter as now
import numpy as np

from ..multihop_20261229.facts import PINS,encode,decode,check,USED
from ..multihop_20261229.native import Writer
from .common import Graph,F,outcomes,digest


def forward(graph,batch=512):
    start=now()
    paths=[]
    hashes=[sha256(),sha256(),sha256()]
    keep=[]
    for i in range(0,len(graph.q),batch):
        q=graph.q[i:i+batch]
        h,heads,state=graph.m.forward(np.zeros((len(q),1,32),F),address=encode(q))
        check(len(graph.m.used)==208 and not np.any(h[:,:,USED:]),'forward contract')
        for acc,x in zip(hashes,[h,np.concatenate(list(heads.values()),axis=-1),state]):
            acc.update(np.ascontiguousarray(x).data)
        paths.extend(decode(h,q))
        keep.append(h[:,0,:USED].copy())
        del h,heads,state
    return np.concatenate(keep),dict(batch=batch,queries=len(paths),full_tensors=208,
            outcome=outcomes(paths,graph.reference),output_sha256=digest(paths),
            **dict(zip(('hidden','heads','states'),[h.hexdigest() for h in hashes])),
            seconds=now()-start,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def run(kit,src,key,output):
    with tempfile.TemporaryDirectory() as work:
        writer=Writer(work)
        graph=Graph(kit,src,key,writer)
        for layout in ('plain','shared'):
            info=graph.set_layout(layout)
            graph.set_clock('plus10')
            post=graph.m.digest()
            h,result=forward(graph)
            meta=dict(world=key,layout=layout,parent=graph.m.parent,installed=info,hia=writer.report,
                      shifted_sha256=post,mode='plus10',**result)
            prefix=output/f'dense-{key}-{layout}'
            # Private, disposable observer output to measure reordering error.
            np.savez_compressed(str(prefix)+'.npz',h=h)
            Path(str(prefix)+'.json').write_text(json.dumps(meta,sort_keys=True,indent=2)+'\n')
            print(key,layout,result['seconds'],result['outcome'],flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('kit','src','output'):
        cli.add_argument(name,type=Path)
    cli.add_argument('key',choices=PINS)
    run(**vars(cli.parse_args()))
