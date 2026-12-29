"""Optional. Validate edited and restored graphs without collecting item-level outputs."""
import argparse
import gc
import json
import os
from pathlib import Path
import tempfile

for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[key]='1'

from tools.hcsn.mqtool_20261229.engine import check
from tools.hcsn.mqtool_20261229.session import initialize,Session
from tools.hcsn.mqtool_20261229.source import load_world,EDITED


def probe(cell,source,world,edited):
    slots=load_world(source,world,edited)
    paths=[(s,(r,)) for s,r,v in slots.values()]
    outputs,_=cell.m.model.evaluate(paths)
    hits=sum(row==(v,) for row,(_,_,v) in zip(outputs,slots.values(),strict=True))
    check(hits==len(slots),'graph mismatch')
    return dict(keys=hits,model_sha256=cell.m.model.digest())


def verify(folder,source,world):
    path=folder/(world+'.db')
    state=initialize(path,source=source,world=world,edited=True)
    gc.collect()
    with Session(path) as session:
        check(state['model_sha256']==EDITED[world],'edited world receipt')
        after=probe(session,source,world,True)
        session.undo(1)
        before=probe(session,source,world,False)
        check(before['model_sha256']!=after['model_sha256'],'nontrivial rollback')
    return dict(edited=after,base=before,writes=state['last_writes'])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('source',type=Path)
    cli.add_argument('world',choices=EDITED)
    args=cli.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(verify(Path(tmp),args.source,args.world),sort_keys=True,indent=2))
