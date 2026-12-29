"""Create an offline, inspectable, single-use Rust checkout experiment."""
from pathlib import Path
import argparse
import base64
import bz2
import difflib
import json
import sys
import tempfile

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_learn_v2_20261229'
HEAD='26686f182825bc04f05d9030b76ac55ed90c1e3a'
TYPED='33347eb1a0d556c506beccd7407302696f3bac38448d191783223325d2b04f80'
SOURCE='e600c5a9b89ab96103d796f01f6e7b6b46340ee21a66f1aaef50e848db334ec4'
MID='b19bc35479f4aa98c8e67002e14e2a9fcee14cce5ba15ea94a59b67d67351504'
NEXT='hepta-neuron/src/cell_next_snapshot.rs'
ROOT='hepta-neuron/src/'
CREDIT=ROOT+'plasticity/temporal_credit.rs'


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':')).encode()


def delta_for(key,old,new):
    path='codex-rs/'+key
    header=f'diff --git a/{path} b/{path}\n'+('' if old else 'new file mode 100644\n')
    return header+''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                        fromfile='a/'+path if old else '/dev/null',tofile='b/'+path))


def assemble(repo,old,later,history):
    sys.path.insert(0,str(repo/'tools/hcsn/int01_20261229'))
    import job
    need,sha=job.ensure,job.sha
    base=json.loads((repo/'research/hcsn_int01_20261229/BASE.json').read_bytes())
    files={}
    folder=Path('research/cell_system_review_20261229')
    rows=json.loads((old/folder/'typed_integration/FINAL_SOURCE.json').read_bytes())
    for j,record in rows.items():
        need(j.startswith('codex-rs/hepta-neuron/src/') and '..' not in j,'typed location')
        b=(old/j).read_bytes()
        need(sha(b)==record['sha256'] and job.blob_id(b)==record['git_blob'],'typed source')
        files[j.removeprefix('codex-rs/')]=b.decode()
    record=(later/folder/'temporal_v2/FINAL_SOURCE.json').read_bytes()
    need(sha(record)=='09a403355341d878e0775c51a0d2b502267d4be6ae8007af97ef244e1e0c1e86','v2 source list')
    for j,record in json.loads(record)['files'].items():
        need(j.startswith('codex-rs/hepta-neuron/src/') and '..' not in j,'v2 location')
        b=(later/j).read_bytes()
        need(sha(b)==record['sha256'] and len(b)==record['bytes'],'v2 source')
        files[j.removeprefix('codex-rs/')]=b.decode()
    base.update({k:job.blob_id(v.encode()) for k,v in files.items()})
    need(job.index_id(base)==SOURCE and len(base)==182 and len(files)==30,'source index')
    need(base[CREDIT]=='4fa8526ddc0de488366f243de065049d5e11c4aa','credit')
    for suffix in ("cell_journal_history.rs","cell_journal_readback.rs","cell_update.rs"):
        k=ROOT+suffix
        raw=(old/'codex-rs'/k).read_bytes()
        need(job.blob_id(raw)==base[k],'fixed parent source')
        files[k]=raw.decode()
    parent=(repo/'research/hcsn_main_delta9_20261229/SUCCESSOR.patch').read_bytes()
    need(sha(parent)=='9bcf63c7aa66d1aeb2de920bf9de4d99cf135366821fefd35bd080e8178bb8d1','six-file parent')
    def overlay(body):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for k,v in files.items():
                (root/k).parent.mkdir(parents=True,exist_ok=True)
                (root/k).write_text(v)
            job.apply_delta(root,body)
            edits={f.relative_to(root).as_posix():f.read_text() for f in root.rglob('*.rs')}
            return {k:v for k,v in edits.items() if v!=files.get(k)}
    changes=overlay(parent)
    index={**base,**{k:job.blob_id(v.encode()) for k,v in changes.items()}}
    need(job.index_id(index)==MID and len(changes)==6,'parent patch')
    del changes[ROOT+'cell_journal_history.rs']
    record=(history/folder/'typed_history/FINAL_SOURCE.json').read_bytes()
    need(sha(record)=='8607c558a0c2a5ba82603ca3e5062dc260f7b2ad7181e3e67684983cae9c5e9a','history source list')
    untouched={}
    for j,row in json.loads(record)['files'].items():
        need(j.startswith('codex-rs/hepta-neuron/src/') and '..' not in j,'history source')
        k=j.removeprefix('codex-rs/')
        b=(history/j).read_bytes()
        need(sha(b)==row['sha256'] and len(b)==row['bytes'] and k not in changes,'history bytes')
        files[k]=b.decode()
        base[k]=untouched[k]=job.blob_id(b)
    need(job.index_id(base)==TYPED and len(base)==183 and len(untouched)==3,'current base')
    old_block="""        CellMixedKernelV1::Temporal(t) => {
            t.model_digest = head(value);
            t.generation = v;
            checked(t.digest())
        }"""
    need(changes[NEXT].count(old_block)==1,'enum case')
    changes[NEXT]=changes[NEXT].replace(old_block,old_block+'\n'+old_block.replace('::Temporal(t)','::TemporalV2(t)'))
    name=ROOT+'lib.rs'
    changes[name]=files[name].replace('mod cell_update;\n','mod cell_update;\npub mod q61_learning;\n')
    name=ROOT+'cell_temporal_v2_journal_tests.rs'
    changes[name]=files[name]+'\n#[path = "q61_learning_tests.rs"]\nmod learner;\n'
    for name in ('q61_learning.rs','q61_learning_tests.rs'):
        changes[ROOT+name]=(HERE/name).read_text()
    patch=''.join(delta_for(k,files.get(k,''),v) for k,v in sorted(changes.items())).encode()
    need(overlay(patch)==changes and len(changes)==9,'replay')
    names={k:dict(before=base.get(k),tree=job.blob_id(v.encode()),sha256=sha(v.encode()))
           for k,v in sorted(changes.items())}
    final={**base,**{k:v['tree'] for k,v in names.items()}}
    need(len(final)==187 and final[CREDIT]==base[CREDIT],'change scope')
    tree=dict(main=HEAD,before=TYPED,older=SOURCE,old_partial=MID,unchanged_history=untouched,tree_files=len(final),
              credit_blob=base[CREDIT],index_sha256=job.index_id(final),
              files=names,patch_sha256=sha(patch))
    raw=(repo/'tools/hcsn/rust_consume_20261228/crates.py').read_bytes()
    need(sha(raw)=='412bca6134cfa80faa3b9208b589b3ff8d2615c0e31ca043f7ced563bd420c46','crate helper')
    core=(repo/'tools/hcsn/int01_20261229/job.py').read_text()
    src=raw.decode().split('def cargo(')[0]+core.split('def resources(')[0]+(HERE/'isolate.py').read_text()
    for name,b in [('BASE',canonical(base)),('TREE',canonical(tree)),('DELTA',patch),('FILES',canonical(files))]:
        src+='\n'+name+'=bz2.decompress(base64.b64decode('+repr(base64.b64encode(bz2.compress(b)))+',validate=True))\n'
        src+='ensure(sha('+name+')=='+repr(sha(b))+','+repr(name+' transport')+')\n'
    src+="""
args=sys.argv[1:]
suite='--all' in args
roots=[Path(a).resolve() for a in args if a!='--all']
if not roots:
    roots=[p/'codex-rs' for p in sorted(Path.home().glob('hepta*')) if (p/'codex-rs/hepta-neuron').is_dir()]
dispatch(json.loads(BASE),json.loads(TREE),DELTA,json.loads(FILES),roots,suite)
"""
    compile(src,'q61-offline','exec')
    return tree,patch,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','old','later','history','output'):
        p.add_argument(name,type=Path)
    p.add_argument('--stage',action='store_true')
    a=p.parse_args()
    tree,patch,payload=assemble(a.repo,a.old,a.later,a.history)
    from job import sha
    for key,data in [('TREE.json',(json.dumps(tree,sort_keys=True,indent=2)+'\n').encode()),
                     ('LEARN.patch',patch)]:
        if a.stage:
            (OUT/key).write_bytes(data)
        if (OUT/key).read_bytes()!=data:
            raise ValueError('not the frozen '+key)
    with a.output.open('xb') as f:
        f.write(payload)
    print(tree['index_sha256'],len(payload),sha(payload))

