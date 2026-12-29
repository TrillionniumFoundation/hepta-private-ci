"""Runtime variant running the same Rust test with binary64 intermediates and F32 checkpoints."""
from pathlib import Path
import argparse
import json
import sys
import textwrap
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'int01_live_20261229'))
from build_peer import build,sha,need,part,SIZES
import live_job as job

NAME='hcsn.vector.f64acc.f32state.v1'
BOUNDS={'0.1B':2,'0.5B':4,'1B':7}


def wide_peer(repo,assets,size):
    base,ids=build(repo,assets,size)
    src=base.decode()
    helper=job.HERE/'precision.py'
    need(sha(helper.read_bytes())=='9dbc6e2b3d178a33df08004f9dd99d18f2ac6e9490a32dc9d32716e5b985bee8','profile source')
    cls=textwrap.dedent(part(helper.read_text(),'    class WideAccumulator(Engine):','    result={'))
    cls=job.once(cls,"validate(x.shape[:2]","require(x.shape[:2]")
    guard="""import resource as limits
available,hard=limits.getrlimit(limits.RLIMIT_AS)
bound=BOUND_GIB<<30
if available!=limits.RLIM_INFINITY:
    bound=min(bound,available)
limits.setrlimit(limits.RLIMIT_AS,(bound,hard))
require(next(int(row.split()[1]) for row in Path('/proc/self/status').read_text().splitlines()
             if row.startswith('Threads:'))==1,'worker threads')
"""
    typed='PROFILE='+repr(NAME)+'\n'+guard.replace('BOUND_GIB',str(BOUNDS[size]))+'\n'+cls
    src=job.once(src,'class Stream:',typed+'\nclass Stream:')
    src=job.once(src,'self.model=Engine()','self.model=WideAccumulator()')
    compile(src,'wide-worker','exec')
    return src.encode(),ids


def wide_package(repo,main,assets,size,direct=False):
    with patch.object(job,'peer',wide_peer):
        tree,worker,plan,raw=job.package(repo,main,assets,size,direct)
    need(tree==json.loads((job.OUT/'TREE.json').read_bytes()),'unchanged Rust')
    # Numerically wider evaluations need a monitored single-test budget.
    src=job.once(raw.decode(),'125 if exact else 85','260 if exact else 85')
    compile(src,'wide-host','exec')
    return tree,worker,plan,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','main','assets','output'):
        p.add_argument(k,type=Path)
    p.add_argument('size',choices=SIZES)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,worker,plan,raw=wide_package(a.repo,a.main,a.assets,a.size,a.direct)
    with a.output.open('xb') as f:
        f.write(raw)
    print(len(raw),sha(raw),sha(worker),sha(plan))
