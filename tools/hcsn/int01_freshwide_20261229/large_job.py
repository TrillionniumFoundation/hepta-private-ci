"""Combine live interpreter execution, an exiting owner and recovery without stored VM frames."""
import argparse
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_freshwide_20261229'
sys.path.insert(0,str(HERE.parent/'int01_fresh_20261229'))
import fresh_job as fresh
from fresh_job import cold,job,need,once,online,PREVIOUS,replay,sha
CASES={k:v for k,v in online.CASES.items() if k in ['HALF','ONE']}


def instrument(src):
    code=fresh.instrument(src)
    for old,new in [('assert_eq!((s,p,n),(0,1,3));','assert_eq!((p,n),(1,3));'),
                    ('let count=if (s,p,n)==(0,1,3)','let count=if (p,n)==(1,3)'),
                    ('let real=plan.size=="0.1B" && i==1;','let real=i==1;')]:
        code=once(code,old,new)
    return code


def install(repo,old,later,size):
    label=next(k for k,v in CASES.items() if v==size)
    base,provided,parent,delta=cold.install(repo,old,later,size)
    need(parent['index_sha256']==PREVIOUS[label],'prior owner')
    changes=replay(provided,delta)
    changes[job.LIVE]=instrument(changes[job.LIVE])
    updated=''.join(job.diff(k,provided.get(k,''),v) for k,v in sorted(changes.items())).encode()
    need(replay(provided,updated)==changes,'source')
    files={k:dict(main=base.get(k),tree=job.blob_id(v.encode()),sha256=sha(v.encode())) for k,v in changes.items()}
    index={**base,**{k:v['tree'] for k,v in files.items()}}
    need(len(index)==186 and set(files)==set(parent['files']) and
         {k for k,v in files.items() if v!=parent['files'][k]}=={job.LIVE},'one live harness change')
    tree=dict(parent,parent_cold=parent['index_sha256'],files=files,index_sha256=job.index_id(index),
              patch_sha256=sha(updated))
    return base,provided,tree,updated


def fixture(repo,compiler):
    source=fresh.fixture(repo,compiler)
    source['issue.py']=once(source['issue.py'].decode(),'(scale,part,step)==(0,1,3)',
                            '(part,step)==(1,3)').encode()
    return source


def package(repo,old,later,assets,library,compiler,size,direct=False):
    tree=install(repo,old,later,size)
    files=fixture(repo,compiler)
    integrity={k:sha(files[k]) for k in ('provider.py','issue.py')}
    with patch.object(online.core,'install',return_value=tree),patch.object(online,'fixture',return_value=files):
        source,fact,raw=online.package(repo,old,later,assets,library,compiler,size,direct)
    need(all(v not in raw for v in [b'vm.bin',b'MESSAGES=',b'CAPTURE.json']),'no archive')
    return source,dict(fact,issue=integrity),raw


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','later','assets','library','compiler','output'):
        p.add_argument(name,type=Path)
    p.add_argument('size',choices=CASES.values())
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,meta,raw=package(a.repo,a.old,a.later,a.assets,a.library,a.compiler,a.size,a.direct)
    os.umask(0o077)
    with a.output.open('xb') as f:
        f.write(raw)
    print(json.dumps(meta,sort_keys=True))
