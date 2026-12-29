"""Package a pinned CPU worker and a no-answers Rust host test."""
from pathlib import Path
import argparse
import sys
import json
import base64
import lzma

from build_peer import build as peer
from build_peer import HERE,SIZES,canonical,need,sha
sys.path.insert(0,str(HERE.parent/'int01_host_main_20261229'))
from main_job import harness,build,once,diff,NEW,index_id,blob_id
from normalize import PANEL,checked,features

OUT=HERE.parents[2]/'research/hcsn_int01_live_20261229'
CASE='cell_journal::tests::temporal::mixed::physical::live::admit_once_call_shared_physical_worker_and_carry_after_seven_commits'
MARKER='\n#[path = "live.rs"]\nmod live;\n'
LIVE='hepta-neuron/src/live.rs'


def selection(repo,main):
    base,src,old,delta=build(main,repo/'research/hcsn_main_delta9_20261229')
    original=(HERE.parent/'int01_host_20261229/physical.rs').read_text()
    extra=(HERE/'live.rs').read_text()
    merged=old.copy()
    merged['files']=old['files'].copy()
    for key,raw in [(NEW,original+MARKER),(LIVE,extra)]:
        merged['files'][key]=dict(main=None,tree=blob_id(raw.encode()),sha256=sha(raw.encode()))
    delta=once(delta.decode(),diff(NEW,'',original),diff(NEW,'',original+MARKER))+diff(LIVE,'',extra)
    final={**base,**{k:v['tree'] for k,v in merged['files'].items()}}
    merged.update(physical_parent=old['index_sha256'],index_sha256=index_id(final),tree_files=len(final),
                  patch_sha256=sha(delta.encode()))
    need(len(final)==181,'source count')
    return base,src,merged,delta.encode()


def input_plan(repo,size,worker,ids,*,worker_hash=None):
    frozen=json.loads(checked(repo/'research/hcsn_forward_panel_20261229/PREDICTIONS.json',PANEL))
    item=next(x for x in frozen['panel'] if x.get('workflow')==8857134 and x['repo']=='vuejs/core')
    prefix=[entry[-1] for entry in item['history'][:6]]
    need(sum(prefix[:4])==3,'selected edit')
    rows=json.loads((repo/'research/hcsn_int01_20261229/BRIDGE.json').read_bytes())['results']
    patch=next(row for row in rows if row['size']==size)['candidates'][3]['patch_sha256']
    need((worker is None)!=(worker_hash is None),'worker pointer')
    plan=dict(size=size,worker=worker_hash if worker is None else sha(worker),encoder=sha((HERE.parent/'int01_host_20261229/normalize.py').read_bytes()),
              ids=ids,patch=patch,inputs=[features(i,prefix[i]) for i in range(2,6)])
    return canonical(plan)


def package(repo,main,assets,size,direct=False,split=False):
    base,files,meta,delta=selection(repo,main)
    worker,ids=peer(repo,assets,size)
    plan=input_plan(repo,size,worker,ids)
    src=harness(repo)
    # A targeted run has no nested journal harness. Count any second title as a failure.
    src=src[:src.index("PARENT='journal::")]+"def outer_harness(raw):\n    return raw,0\n\n"+src[src.index("def monitor("):]
    src=src[:src.index('"""Only run the designated consumer test')]+(HERE/'probe.py').read_text()+'\n'+src[src.index('"""Offline qualification'):]
    src=once(src,"filtered==332,'one test'", "filtered==333,'one test'")
    src+='\nimport lzma\n'
    for key,b in [('base',canonical(base)),('meta',canonical(meta)),('delta',delta),
                  ('files',canonical(files)),('PLAN',plan),('PEER',worker)]:
        if key=='PEER' and split:
            src+="PEER=Path('peer.material').read_bytes()\n"
        else:
            encoded=base64.b85encode(lzma.compress(b,preset=6))
            src+=key+'=lzma.decompress(base64.b85decode('+repr(encoded)+'))\n'
        src+='ensure(sha('+key+')=='+repr(sha(b))+','+repr('transport '+key)+')\n'
    if direct:
        src+='roots=[Path('+repr(str((main/'codex-rs').resolve()))+')]\n'
    else:
        src+="roots=[p/'codex-rs' for p in sorted(Path.home().glob('hepta*')) if (p/'codex-rs/hepta-neuron').is_dir()]\n"
    src+='CASE='+repr(CASE)+'\ninvoke(json.loads(base),json.loads(meta),delta,roots,json.loads(files))\n'
    compile(src,'live-physical-study','exec')
    return meta,worker,plan,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','main','assets','output'):
        p.add_argument(k,type=Path)
    p.add_argument('size',choices=SIZES)
    p.add_argument('--direct',action='store_true')
    p.add_argument('--split',action='store_true')
    p.add_argument('--stage',action='store_true')
    a=p.parse_args()
    tree,worker,plan,job=package(a.repo,a.main,a.assets,a.size,a.direct,a.split)
    if a.stage:
        (OUT/'TREE.json').write_text(json.dumps(tree,indent=2)+'\n')
    need(tree==json.loads((OUT/'TREE.json').read_bytes()),'fixed integration selection')
    with a.output.open('xb') as out:
        out.write(job)
    if a.split:
        with (a.output.parent/'peer.material').open('xb') as out:
            out.write(worker)
    print(tree['index_sha256'],len(job),sha(job),sha(worker),sha(plan))
