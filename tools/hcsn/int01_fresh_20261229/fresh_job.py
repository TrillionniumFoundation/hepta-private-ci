"""Combine live interpreter execution, an exiting owner and recovery without stored VM frames."""
import argparse
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_fresh_20261229'
sys.path.insert(0,str(HERE.parent/'int01_cold_20261229'))
sys.path.insert(0,str(HERE.parent/'int01_online_20261229'))
import cold_job as cold
from cold_job import job,need,once,replay,sha
from check_cold import INDEX as PREVIOUS
import online_job as online

SCALE='0.1B'


def instrument(src):
    code=once(src,'    let queue=replies(&plan.size);\n','')
    code=once(code,'                    let seq=queue.iter().find(|s|s.part==i && s.step==n).unwrap();\n','')
    code=once(code,'                    assert_eq!(planned.snapshot,before);',
        '''                    assert_eq!(planned.snapshot,before);
                    let (seq,wire)=replies(&plan.size,i,n,&before,&batch.pending.as_ref().unwrap().0);''')
    code=once(code,'                    Some((stamp,counts,rechecked))','                    Some((stamp,counts,rechecked,wire))')
    code=once(code,'if let Some((stamp,counts,rechecked))=key','if let Some((stamp,counts,rechecked,wire))=key')
    code=once(code,'vm.push(json!({"step":n,','vm.push(json!({"wire":wire,"step":n,')
    code=once(code,'    let seq=replies(&plan.size).into_iter().find(|x|x.part==i && x.step==3).unwrap();',
                   '    let (seq,wire)=replies(&plan.size,i,3,&pending.snapshot,&row);')
    code=once(code,'    let stamp=json!({"anchor":','    let stamp=json!({"wire":wire,"anchor":')
    start=code.index('fn replies(size:&str)')
    end=code.index('    let mut output=vec![];',start)
    code=code[:start]+(HERE/'issue.rs').read_text()+code[end:]
    start=code.index('    assert_eq!(output.iter().map(')
    end=code.index('fn bytes(f:',start)
    code=code[:start]+'''    assert!(failed.is_empty());
    assert_eq!(output.len(),1);
    let seq=output.pop().unwrap();
    assert_eq!((seq.part,seq.step),(i,n));
    assert_eq!(seq.accepted.source,request);
    (seq,evidence)
}

'''+code[end:]
    need('vm.bin' not in code and 'queue.iter()' not in code and 'replies(&plan.size);' not in code,
         'remove frame archive')
    return code


def install(repo,old,later):
    base,provided,parent,delta=cold.install(repo,old,later,SCALE)
    need(parent['index_sha256']==PREVIOUS['SMALL'],'prior owner')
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
    files=online.fixture(repo,compiler)
    files['issue.py']=(HERE/'issue.py').read_bytes()
    files['provider.py']=(repo/'tools/hcsn/int01_handoff_20261229/provider.py').read_bytes()
    return files


def package(repo,old,later,assets,library,compiler,direct=False):
    tree=install(repo,old,later)
    files=fixture(repo,compiler)
    integrity={k:sha(files[k]) for k in ('provider.py','issue.py')}
    with patch.object(online.core,'install',return_value=tree),patch.object(online,'fixture',return_value=files):
        source,fact,raw=online.package(repo,old,later,assets,library,compiler,SCALE,direct)
    need(all(v not in raw for v in [b'vm.bin',b'MESSAGES=',b'CAPTURE.json']),'no archive')
    return source,dict(fact,issue=integrity),raw


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','later','assets','library','compiler','output'):
        p.add_argument(name,type=Path)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,meta,raw=package(a.repo,a.old,a.later,a.assets,a.library,a.compiler,a.direct)
    os.umask(0o077)
    with a.output.open('xb') as f:
        f.write(raw)
    print(json.dumps(meta,sort_keys=True))
