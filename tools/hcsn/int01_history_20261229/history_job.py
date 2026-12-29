"""Keep upstream typed history intact while checking real HIA-produced Cell states in reverse order."""
from pathlib import Path
import argparse
import json
import os
import sys
import tempfile
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_history_20261229'
sys.path.insert(0,str(HERE.parent/'int01_native_20261229'))
import native_job as core
from native_job import job,need,sha,once,apply_delta,LIBRARY

HEAD='26686f182825bc04f05d9030b76ac55ed90c1e3a'
HISTORY='hepta-neuron/src/cell_journal_history.rs'
NEW_BASE='33347eb1a0d556c506beccd7407302696f3bac38448d191783223325d2b04f80'
PREVIOUS='a5763db0934c96020a3919bece73b3ff3c0c5ecd6cafcb72c9f6ce334edc12af'
LIST='8607c558a0c2a5ba82603ca3e5062dc260f7b2ad7181e3e67684983cae9c5e9a'


def adapter(live):
    live=once(live,'    let mut traces:Vec<Value>=vec![];',
             '    let mut traces:Vec<Value>=vec![];\n    let mut checked_history=vec![];')
    live=once(live,'        let mut expected=vec![];',"""        let mut expected=vec![];
        let mut queries=vec![];
        let mut committed=vec![];""")
    live=once(live,'                let cp=view.partition_snapshot.checkpoint;',"""                queries.push(crate::CellHistoricalCheckpointQueryV1 {
                    commit_frame_anchor:view.shared_frame_anchor,
                    scope:rec.scope.clone(),
                    operation_id:rec.operation_id.clone(),
                    semantic_request_digest:rec.semantic_request_digest,
                });
                committed.push(crate::CellHistoricalCheckpointV1::<Bound> {
                    commit_frame_anchor:view.shared_frame_anchor,
                    partition_snapshot:view.partition_snapshot.clone(),
                    receipt:view.receipt.clone(),
                });
                let cp=view.partition_snapshot.checkpoint;""")
    boundary='        drop(handle);\n        let immutable=frame_hash(&f);'
    live=once(live,boundary,(HERE/'history.rs').read_text()+boundary)
    return once(live,'    let result=json!({"native":','    let result=json!({"history":checked_history,"native":')


def replay(sources,delta):
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for k,v in sources.items():
            (root/k).parent.mkdir(exist_ok=True,parents=True)
            (root/k).write_text(v)
        apply_delta(root,delta)
        new={p.relative_to(root).as_posix():p.read_text() for p in root.rglob('*.rs')}
        return {k:v for k,v in new.items() if sources.get(k)!=v}


def install(repo,old,later,history):
    base,provided,prior,delta=core.install(repo,old,later,16)
    need(prior['index_sha256']==PREVIOUS and len(base)==182,'earlier integration')
    for k in prior['files']:
        if k in base and k not in provided:
            raw=(old/'codex-rs'/k).read_bytes()
            need(job.blob_id(raw)==base[k],'baseline recovery')
            provided[k]=raw.decode()
    changes=replay(provided,delta)
    need(set(changes)==set(prior['files']) and all(job.blob_id(v.encode())==prior['files'][k]['tree']
                                               for k,v in changes.items()),'parent patch')
    removed=job.blob_id(changes.pop(HISTORY).encode())
    record=(history/'research/cell_system_review_20261229/typed_history/FINAL_SOURCE.json').read_bytes()
    need(sha(record)==LIST,'typed history')
    upstream={}
    for name,ref in json.loads(record)['files'].items():
        need(name.startswith('codex-rs/hepta-neuron/src/') and '..' not in name,'source path')
        key=name.removeprefix('codex-rs/')
        raw=(history/name).read_bytes()
        need(len(raw)==ref['bytes'] and sha(raw)==ref['sha256'] and key not in changes,'history identity')
        provided[key]=raw.decode()
        base[key]=upstream[key]=job.blob_id(raw)
    need(len(upstream)==3 and len(base)==183 and job.index_id(base)==NEW_BASE and base[HISTORY]!=removed,'new root')
    changes[job.LIVE]=adapter(changes[job.LIVE])
    fresh=''.join(job.diff(k,provided.get(k,''),v) for k,v in sorted(changes.items())).encode()
    need(replay(provided,fresh)==changes,'isolated source replay')
    meta={k:dict(main=base.get(k),tree=job.blob_id(v.encode()),sha256=sha(v.encode())) for k,v in changes.items()}
    full={**base,**{k:v['tree'] for k,v in meta.items()}}
    need(len(full)==187 and not set(meta).intersection(upstream),'upstream preserved')
    tree=dict(main=HEAD,robust=prior['robust'],before=NEW_BASE,parent_main=prior['main'],
              parent_tree=PREVIOUS,upstream=upstream,excluded_history=removed,files=meta,tree_files=len(full),
              index_sha256=job.index_id(full),patch_sha256=sha(fresh))
    return base,provided,tree,fresh


def package(repo,old,later,history,assets,library,direct=False):
    source=install(repo,old,later,history)
    with patch.object(core,'install',return_value=source):
        raw=core.package(repo,old,later,assets,'0.1B',library,False)
    tree,worker,plan,script=raw
    text=script.decode()
    for before,after in [('==347 and names.count(CASE)','==349 and names.count(CASE)'),
                         ('346 filtered out','348 filtered out'),("filtered==346,'one test'","filtered==348,'one test'")]:
        text=once(text,before,after)
    if direct:
        before="roots=[p/'codex-rs' for p in sorted(Path.home().glob('hepta*')) if (p/'codex-rs/hepta-neuron').is_dir()]"
        text=once(text,before,'roots=[Path('+repr(str((history/'codex-rs').resolve()))+')]')
    compile(text,'history-native','exec')
    return tree,worker,plan,text.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','old','later','history','assets','library','output'):
        p.add_argument(k,type=Path)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,worker,plan,script=package(a.repo,a.old,a.later,a.history,a.assets,a.library,a.direct)
    os.umask(0o077)
    with a.output.open('xb') as out:
        out.write(script)
    print(len(script),sha(script),tree['index_sha256'],sha(worker),sha(plan))
