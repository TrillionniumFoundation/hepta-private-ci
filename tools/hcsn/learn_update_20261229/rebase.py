"""Preserve the upstream typed update while replaying the frozen local proposal study."""
import argparse
import base64
import bz2
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'learn_real_20261229'))
import bundle

REV='c2ac0ba882a14cf3fff6d838cba6daa81ebee54b'
BEFORE='4e58f321eb1989f76bbc4b5f08ad93ffdb1728282e4b454dea2db0af2558af2e'
PREFIX='hepta-neuron/src/'
UPSTREAM={'cell_temporal_v2_mixed_tests.rs':'b921b0c26798a8be4ad959bf06159acc1eead910',
    'cell_update.rs':'dd23689e9dc2bd1fb8adda51b5ed2508acb15a8d',
    'cell_update_typed_journal_tests.rs':'3ee56f7902f9f3db9646ae7d7983867d699bfd24'}
TESTS=['mixed_update_proposals_preserve_every_partition_and_reopen_without_adoption',
       'role_bound_v2_update_proposals_preserve_seal_generation_and_durable_state',
       'temporal_v2_update_proposals_preserve_fractional_durable_state']


def rebase(repo,old,v2,hist,latest,packet):
    prior,raw,packed,wire=bundle.source(repo,old,v2,hist,packet)
    from job import blob_id,sha,apply_delta,ensure,index_id
    ensure(sha(raw)==BEFORE and len(packed)==1627304,'prior identity')
    src=raw.decode()
    def unpack(name):
        match=re.search(r"(?m)^"+name+r"=bz2\.decompress\(base64\.b64decode\(b'([A-Za-z0-9+/=]+)'",src)
        return bz2.decompress(base64.b64decode(match[1],validate=True))
    base=json.loads(unpack('BASE'))
    files=json.loads(unpack('FILES'))
    delta=unpack('DELTA')
    ensure(sha(delta)==prior['patch_sha256'],'old patch')
    def changes(overlay):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            for name,body in files.items():
                (root/name).parent.mkdir(parents=True,exist_ok=True)
                (root/name).write_text(body)
            apply_delta(root,overlay)
            return {f.relative_to(root).as_posix():f.read_text() for f in root.rglob('*.rs')
                    if f.read_text()!=files.get(f.relative_to(root).as_posix())}
    original=changes(delta)
    ensure(index_id({**base,**{k:blob_id(v.encode()) for k,v in original.items()}})==prior['index_sha256'],
           'old tree')
    metadata={}
    updated=dict(original)
    edited=updated.pop(PREFIX+'cell_update.rs')
    for name,blob in UPSTREAM.items():
        k=PREFIX+name
        data=(latest/'codex-rs'/k).read_bytes()
        ensure(blob_id(data)==blob and k not in updated,'new upstream file')
        metadata[k]=dict(sha256=sha(data),blob=blob,length=len(data))
        base[k]=blob
        files[k]=data.decode()
    canonical=files[PREFIX+'cell_update.rs'].replace('use crate::CellKernelV1;\n','').replace(
        'fn propose_cell_update<K: CellKernelV1>','fn propose_cell_update<K: crate::CellKernelV1>')
    ensure(canonical==edited,'typed update changed beyond import path')
    patch=''.join(bundle.parent.delta_for(k,files.get(k,''),v) for k,v in sorted(updated.items())).encode()
    ensure(changes(patch)==updated and len(updated)==9 and len(base)==184,'overlap')
    names={k:dict(before=base.get(k),tree=blob_id(v.encode()),sha256=sha(v.encode()))
           for k,v in sorted(updated.items())}
    final={**base,**{k:v['tree'] for k,v in names.items()}}
    ensure(len(final)==189 and all(final[k]==metadata[k]['blob'] for k in metadata),'upstream preserved')
    ensure(all(v==prior['files'][k] for k,v in names.items()),'changed trial code')
    tree=dict(main=REV,before=index_id(base),parent_tree=prior['index_sha256'],upstream=metadata,
              tree_files=len(final),index_sha256=index_id(final),patch_sha256=sha(patch),files=names,
              credit_blob=base[PREFIX+'plasticity/temporal_credit.rs'])
    engine=src[:src.index('BASE=bz2.decompress')]
    def change(a,b):
        nonlocal engine
        ensure(engine.count(a)==1,a)
        engine=engine.replace(a,b)
    change('==352 and focus','==355 and focus')
    change('351 filtered out','354 filtered out')
    change('ok. 352 passed','ok. 355 passed')
    change('timeout=440','timeout=900')
    change('        runlines={}',"""
        upstream=[]
        for suffix in """+repr(TESTS)+""":
            matched=[key for key in names if key.endswith('::update::'+suffix)]
            ensure(len(matched)==1,'upstream test name')
            output,err=run([str(binary),'--exact',matched[0],'--test-threads=1'])
            ensure('test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 354 filtered out' in output,
                   'upstream test')
            ensure(not err.strip(),'upstream stderr')
            upstream.extend(matched)
        runlines={}""")
    change('        result=dict(replay=evidence,','        result=dict(upstream_update=upstream,replay=evidence,')
    for name,payload in [('BASE',bundle.parent.canonical(base)),('TREE',bundle.parent.canonical(tree)),
                        ('DELTA',patch),('FILES',bundle.parent.canonical(files))]:
        engine+='\n'+name+'=bz2.decompress(base64.b64decode('+repr(base64.b64encode(bz2.compress(payload)))+',validate=True))\n'
        engine+='ensure(sha('+name+')=='+repr(sha(payload))+','+repr(name+' transport')+')\n'
    engine+='\n'+src[src.index('WIRE={'):]
    compile(engine,'c2ac-rebase','exec')
    job=engine.encode()
    ensure(len(job)<300000,'compact caller')
    return job,dict(tree=tree,wire=wire,script_sha256=sha(job),script_bytes=len(job),
                    parent_script=BEFORE,same_replay_source=True,normalized_proposal_equal=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('repo','old','v2','hist','latest','packet','output'):
        p.add_argument(key,type=Path)
    a=p.parse_args()
    raw,details=rebase(a.repo,a.old,a.v2,a.hist,a.latest,a.packet)
    with a.output.open('xb') as out:
        out.write(raw)
    print(json.dumps(details,indent=2,sort_keys=True))
