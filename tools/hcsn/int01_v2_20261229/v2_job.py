"""Reassemble pinned upstream TemporalTrace V2 with a test-only live HCSN consumer."""
from pathlib import Path
import argparse
import json
import sys
import tempfile
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_v2_20261229'
sys.path.insert(0,str(HERE.parent/'int01_wide_20261229'))
from wide_job import wide_peer,job
from job import apply_delta
from normalize import checked
from worker_test import global_bindings

sha,need,once=job.sha,job.need,job.once
HEAD='32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5'
SOURCE='e600c5a9b89ab96103d796f01f6e7b6b46340ee21a66f1aaef50e848db334ec4'
FIRST='fffb5443ad68a9d48f52f63a494012c489efae19c0c750124810c5b8d8081c7c'
FINAL='09a403355341d878e0775c51a0d2b502267d4be6ae8007af97ef244e1e0c1e86'
NEXT='hepta-neuron/src/cell_next_snapshot.rs'


def upgrade_snapshot(code):
    # The old fixture constructs V1. Cover the new explicit variant as well.
    original="""        CellMixedKernelV1::Temporal(t) => {
            t.model_digest = head(value);
            t.generation = v;
            checked(t.digest())
        }"""
    return once(code,original,original+'\n'+original.replace('::Temporal(t)','::TemporalV2(t)'))


def upgrade_adapter(code):
    old='fn partition(i: usize, age: &Epoch, prior: Digest32) -> Partition {'
    code=once(code,old,old+"""
    partition_with_trace(i,age,prior,false)
}

fn trace_tau(i:usize)->u64 {
    match i {
        1=>86_400_000_000,
        2=>30_001,
        _=>panic!("not a trace partition"),
    }
}

fn partition_with_trace(i:usize,age:&Epoch,prior:Digest32,v2:bool)->Partition {""")
    old='    cfg.native_config_digest = match &mut def.native {'
    code=once(code,old,"""    if v2 && temporal(i) {
        def.state_schema_digest=d("temporal8.q61.v2");
        def.native=CellMixedKernelV1::TemporalV2(crate::TemporalTraceConfigV2 {
            model_digest:head,
            normalization_digest:cfg.normalization_digest,
            generation:version,width:8,time_constant_micros:trace_tau(i),
        });
    }
"""+old)
    old='    };\n    cfg.resource_envelope = NeuronResourceEnvelopeV1 {'
    return once(code,old,"""        CellMixedKernelV1::TemporalV2(k) => {
            assert!(v2 && temporal(i));
            checked(k.digest())
        }
"""+old)


def upgrade_live(code):
    original='    let mut readbacks=0;'
    code=once(code,original,original+"""
    let mut traces:Vec<Value>=vec![];
    let mut old_schema_refusals=0;
    let mut trace_reopens=0;""")
    code=once(code,'let table:Table=(0..7).map(|i|partition(i,&age,parent)).collect();',"""
        let table:Table=(0..7).map(|i|partition_with_trace(i,&age,parent,true)).collect();
        let legacy:Table=(0..7).map(|i|partition(i,&age,parent)).collect();
        let mut states:[Option<(u64,Vec<i128>)>;2]=[None,None];""".strip())
    old='                assert_eq!(matches!(cp,Some(CellMixedCheckpointV1::Temporal(_))),temporal(i));'
    code=once(code,old,(HERE/'observe.rs').read_text().rstrip())
    old='                assert_eq!(*old,expected[7*step+i]);'
    code=once(code,old,old+"""
                if temporal(i) {
                    let snapshot=checked(handle.snapshot(&p.scope));
                    let Some(CellMixedCheckpointV1::TemporalV2(trace))=snapshot.checkpoint
                        else {panic!("V2 lost on reopen")};
                    let (stamp,values)=states[i-1].as_ref().unwrap();
                    assert_eq!(trace.monotonic_micros(),*stamp);
                    assert_eq!(trace.trace_q61(),values.as_slice());
                    assert_eq!(trace.digest(),prior[i]);
                    trace_reopens+=1;
                }""")
    old='        let ro=checked(CellOwnerJournalReadbackV1::open('
    code=once(code,old,"""        let immutable=frame_hash(&f);
        assert!(owner(&f,legacy.clone()).is_err());
        assert!(CellOwnerJournalReadbackV1::open(
            f.file("typed"),witness(&f),legacy,LIMIT,
        ).is_err());
        old_schema_refusals+=2;
        assert_eq!(immutable,frame_hash(&f));
"""+old)
    old='    let result=json!({"records":batch.receipts,"worker":plan.worker,"size":plan.size,'
    return once(code,old,"""    assert_eq!((traces.len(),trace_reopens,old_schema_refusals),(8,8,4));
    let result=json!({"trace_frames":traces,"trace_reopens":trace_reopens,
                      "old_schema_refusals":old_schema_refusals,
                      "records":batch.receipts,"worker":plan.worker,"size":plan.size,""")


def apply_in_temp(main,base,tree,delta):
    sources={}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for k,row in tree['files'].items():
            if row['main']:
                b=(main/'codex-rs'/k).read_bytes()
                need(job.blob_id(b)==row['main']==base[k],k)
                (root/k).parent.mkdir(exist_ok=True,parents=True)
                (root/k).write_bytes(b)
        apply_delta(root,delta)
        for k,row in tree['files'].items():
            b=(root/k).read_bytes()
            need(sha(b)==row['sha256'] and job.blob_id(b)==row['tree'],k)
            sources[k]=b.decode()
    return sources


def selection(repo,old,later):
    base,provided,meta,patch_bytes=job.selection(repo,old)
    folder=later/'research/cell_system_review_20261229/temporal_v2'
    first=json.loads(checked(folder/'SOURCE_BEFORE_FIRST.json',FIRST))
    final=json.loads(checked(folder/'FINAL_SOURCE.json',FINAL))
    need(len(provided)==25 and all(first['baseline']['codex-rs/'+k]==sha(v.encode())
                                   for k,v in provided.items()),'baseline files')
    added=[]
    replaced=[]
    for path,row in final['files'].items():
        need(path.startswith('codex-rs/hepta-neuron/src/') and '..' not in path,'file prefix')
        b=checked(later/path,row['sha256'])
        k=path.removeprefix('codex-rs/')
        need(len(b)==row['bytes'] and k not in meta['files'],'overlap')
        (replaced if k in base else added).append(k)
        provided[k]=b.decode()
        base[k]=job.blob_id(b)
    need(len(added)==5 and len(replaced)==3 and len(base)==182 and job.index_id(base)==SOURCE,'source tree')
    # Read the installed revision before targeting the two enum dispatches.
    before=apply_in_temp(old,base,meta,patch_bytes)
    unadapted=job.index_id({**base,**{k:r['tree'] for k,r in meta['files'].items()}})
    delta=patch_bytes.decode()
    for name,fn in [(NEXT,upgrade_snapshot),(job.NEW,upgrade_adapter),(job.LIVE,upgrade_live)]:
        old_src=before[name]
        new=fn(old_src)
        delta=once(delta,job.diff(name,'',old_src),job.diff(name,'',new))
        meta['files'][name]=dict(main=None,tree=job.blob_id(new.encode()),sha256=sha(new.encode()))
    final_map={**base,**{k:r['tree'] for k,r in meta['files'].items()}}
    meta=dict(main=HEAD,robust=meta['robust'],before=SOURCE,previous_live=meta['index_sha256'],
              previous_main=meta['main'],unadapted=unadapted,files=meta['files'],added=added,replaced=replaced,
              upstream_blobs={k:base[k] for k in sorted(added+replaced)},tree_files=len(final_map),
              index_sha256=job.index_id(final_map),patch_sha256=sha(delta.encode()))
    after=apply_in_temp(old,base,meta,delta.encode())
    need(len(final_map)==186 and {k for k in before if before[k]!=after[k]}=={NEXT,job.NEW,job.LIVE},
         'consumer-only edits')
    return base,provided,meta,delta.encode()


def package(repo,old,later,assets,size,direct=False):
    source=selection(repo,old,later)
    with patch.object(job,'selection',return_value=source),patch.object(job,'peer',wide_peer):
        tree,peer,plan,raw=job.package(repo,later,assets,size,direct)
    global_bindings(peer)
    src=raw.decode()
    for old,new in [('==334 and names.count(CASE)','==347 and names.count(CASE)'),
                    ('333 filtered out','346 filtered out'),
                    ("filtered==333,'one test'","filtered==346,'one test'"),
                    ('125 if exact else 85','260 if exact else 85')]:
        src=once(src,old,new)
    compile(src,'v2-job','exec')
    return tree,peer,plan,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','later','assets','output'):
        p.add_argument(name,type=Path)
    p.add_argument('size',choices=job.SIZES)
    p.add_argument('--direct',action='store_true')
    a=p.parse_args()
    tree,worker,plan,payload=package(a.repo,a.old,a.later,a.assets,a.size,a.direct)
    with a.output.open('xb') as f:
        f.write(payload)
    print(len(payload),sha(payload),tree['index_sha256'],sha(worker),sha(plan))
