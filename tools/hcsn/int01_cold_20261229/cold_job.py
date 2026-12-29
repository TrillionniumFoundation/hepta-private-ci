"""Insert a test-only CJ03 child exit and recover the typed request in the supervisor."""
import argparse
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_cold_20261229'
sys.path.insert(0,str(HERE.parent/'int01_owner_20261229'))
import make_job as owner
from make_job import CASES,job,once,need,sha,replay
from check_owner import INDEX as PREVIOUS


def live(src):
    code=once(src,'    let mut vm=vec![];', '    let mut vm=vec![];\n    let mut cold=vec![];')
    marker='    use crate::temporal_trace_v2::native_probe;'
    code=once(code,marker,'    if std::env::var_os(SLOT).is_some() {writer(&plan)}\n'+marker)
    start=code.index('                let prepared=checked(prepare_cell_step(')
    end=code.index('                assert!(checked(handle.pending_inference',start)
    code=code[:start]+(HERE/'resume.rs').read_text()+code[end:]
    code=once(code,'    let result=json!({"vm":vm,','    assert_eq!(cold.len(),2);\n    let result=json!({"cold":cold,"vm":vm,')
    return code+'\n'+(HERE/'cold.rs').read_text()


def install(repo,old,later,size):
    base,provided,parent,delta=owner.install(repo,old,later,size)
    label=next(k for k,v in CASES.items() if v==size)
    need(parent['index_sha256']==PREVIOUS[label],'owner revision')
    changes=replay(provided,delta)
    changes[job.LIVE]=live(changes[job.LIVE])
    patch_data=''.join(job.diff(k,provided.get(k,''),v) for k,v in sorted(changes.items())).encode()
    need(replay(provided,patch_data)==changes,'source replay')
    files={k:dict(main=base.get(k),tree=job.blob_id(v.encode()),sha256=sha(v.encode())) for k,v in changes.items()}
    updated={**base,**{k:v['tree'] for k,v in files.items()}}
    need(len(updated)==186 and set(files)==set(parent['files'])
         and {k for k,v in files.items() if v!=parent['files'][k]}=={job.LIVE},'one change')
    tree=dict(parent,parent_owner=parent['index_sha256'],files=files,index_sha256=job.index_id(updated),
              patch_sha256=sha(patch_data))
    return base,provided,tree,patch_data


def package(repo,old,later,assets,library,size,direct=False):
    source=install(repo,old,later,size)
    with patch.object(owner,'install',return_value=source):
        return owner.package(repo,old,later,assets,library,size,direct)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','later','assets','library','output'):
        p.add_argument(name,type=Path)
    p.add_argument('size',choices=CASES.values())
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,job_record,raw=package(a.repo,a.old,a.later,a.assets,a.library,a.size,a.direct)
    os.umask(0o077)
    with a.output.open('xb') as dest:
        dest.write(raw)
    print(json.dumps(job_record,sort_keys=True))
