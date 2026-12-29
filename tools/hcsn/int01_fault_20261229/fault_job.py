"""Repeat the recorded 0.1B path and check two independent error layers on fresh owner processes."""
from pathlib import Path
import argparse
import json
import os
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_fault_20261229'
sys.path.insert(0,str(HERE.parent/'int01_cache_20261229'))
import cache_job as cache
from cache_job import core,parent,job,KERNEL,LIBRARY,replay,need,sha,once,global_bindings

BASE='30ab03b535ec82d7355dc5bbbc6e1d0e2c9062538cd86f014c35d4d0bc1a5c71'
GUARD='hepta-neuron/src/cell_journal_transition.rs'
ORIGINAL_GUARD='8831f0073fc16989f69dbd54de9098bf255e3937'


def worker():
    b=cache.worker()
    need(sha(b)=='6832911d03de1491b5f7414b02402c5d388c1670c8ee97076c023e4428b08d69','worker parent')
    src=once(b.decode(),'    cache=Cache(capacity)','''    cache=Cache(capacity)
    diagnostic=sys.argv[2:]==['diagnostic']
    flipped=False''')
    p='        request=source.read(VECTOR)'
    src=once(src,p,"""        if diagnostic and tag==b'F':
            ensure(not flipped and cache.count==cache.capacity==30 and n==30,'armed for test only')
            cache.arena[VECTOR+15]^=1
            flipped=True
            sink.write(b'F')
            sink.flush()
            continue
"""+p)
    src=once(src,'    ensure(cache.epoch==2 and sys.getsizeof(cache)',
             '    ensure(cache.epoch==(1 if diagnostic else 2) and sys.getsizeof(cache)')
    compile(src,'fault-service','exec')
    global_bindings(src.encode())
    return src.encode()


def kernel(src):
    # The journal-only arm does not evaluate integrate_q61 on the tested replay.
    early='        let trace_q61 = match previous {'
    src=once(src,early,early+"""
            #[cfg(test)]
            Some(_) if diagnostic::omit_shadow() => {
                diagnostic::bypass();
                native.as_ref().unwrap().0.clone()
            }""")
    src=once(src,'                assert_eq!(&trace_q61, x, "native Q61 disagrees with shadow");',"""
                if !diagnostic::omit_shadow() && &trace_q61 != x {
                    diagnostic::rejected();
                    return Err(CellExecutionError::StateTransitionRejected);
                }""")
    p='        let bridge=borrow.as_mut()?;'
    src=once(src,p,"""        if let Some(value)=super::diagnostic::evaluate(old,drive,tau,dt) {
            return Some(value);
        }
"""+p)
    return src+'\n#[cfg(test)]\npub(crate) mod diagnostic {\n'+(HERE/'diagnostic.rs').read_text()+'}\n'


def observer(src):
    p='        || receipt.checkpoint_after != checkpoint.digest()'
    return once(src,p,"""        || {
            let actual=checkpoint.digest();
            #[cfg(test)]
            crate::temporal_trace_v2::diagnostic::observe(receipt.checkpoint_after,actual);
            receipt.checkpoint_after != actual
        }""")


def driver(src):
    p='    native_probe::start();'
    src=once(src,p,"""    if let Some(root)=std::env::var_os("HCSN_DIAG_FIXTURE") {
        diagnostic_child(&plan,std::path::PathBuf::from(root));
        return;
    }
    let mut fault_trials=vec![];
"""+p)
    p='        drop(handle);\n        let immutable=frame_hash(&f);'
    src=once(src,p,"""        drop(handle);
        fault_trials.push(check_damage(&f,g,parent,&age,&queries,&expected,&prior));
        let immutable=frame_hash(&f);""")
    p='    let result=json!({"history":'
    src=once(src,p,'    let result=json!({"faults":fault_trials,"history":')
    return src+'\n'+once((HERE/'child.rs').read_text(),'CASE_NAME',job.CASE)


def install(repo,old,later,history):
    base,provided,prior,delta=cache.install(repo,old,later,history)
    need(prior['index_sha256']==BASE and base[GUARD]==ORIGINAL_GUARD and GUARD not in prior['files'],'cache parent')
    changes=replay(provided,delta)
    changes[KERNEL]=kernel(changes[KERNEL])
    changes[job.LIVE]=driver(changes[job.LIVE])
    changes[GUARD]=observer(provided[GUARD])
    new=''.join(job.diff(k,provided.get(k,''),v) for k,v in sorted(changes.items())).encode()
    need(replay(provided,new)==changes,'isolated source replay')
    meta={k:dict(main=base.get(k),tree=job.blob_id(v.encode()),sha256=sha(v.encode())) for k,v in changes.items()}
    final={**base,**{k:v['tree'] for k,v in meta.items()}}
    need(len(final)==187 and {k for k,v in meta.items() if prior['files'].get(k)!=v}==
         {KERNEL,job.LIVE,GUARD},'only the observer and test')
    tree=dict(prior,parent_cache=BASE,files=meta,index_sha256=job.index_id(final),patch_sha256=sha(new))
    return base,provided,tree,new


def package(repo,old,later,history,assets,library,direct=False):
    source=install(repo,old,later,history)
    service=worker()
    with patch.object(cache,'install',return_value=source),patch.object(cache,'worker',return_value=service):
        tree,model,plan,body=cache.package(repo,old,later,history,assets,library,direct)
    anchor='    print(\'RESULT\',json.dumps(row'
    block="""    panels=data.pop('faults')
    ensure(len(panels)==2 and all(len(x['runs'])==3 for x in panels),'six isolated owner checks')
    raw=json.dumps(panels,separators=(',',':'),sort_keys=True).encode()
    data['fault_sha256']=sha(raw)
    data['fault_b64z']=base64.b64encode(zlib.compress(raw,9)).decode()
"""
    src=once(body.decode(),anchor,block+anchor)
    compile(src,'history-fault','exec')
    return tree,model,plan,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','old','later','history','assets','library','output'):
        p.add_argument(k,type=Path)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,model,plan,script=package(a.repo,a.old,a.later,a.history,a.assets,a.library,a.direct)
    os.umask(0o077)
    with a.output.open('xb') as out:
        out.write(script)
    print(len(script),sha(script),tree['index_sha256'],sha(model),sha(plan))
