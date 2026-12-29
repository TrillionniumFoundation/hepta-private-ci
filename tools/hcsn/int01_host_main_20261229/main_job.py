"""Rebuild a typed Cell physical replay on 609a143a plus the six-file successor study."""
from pathlib import Path
import sys
import argparse
import json
import base64
import bz2
import re

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_host_main_20261229'
sys.path.insert(0,str(HERE.parent/'int01_host_20261229'))
from hostbundle import COLD,PLACE,NEW,MARKER,BASE,RUST_CASE,diff,generate,sha,index_id,blob_id,once,need,script
from normalize import canonical,evidence,SIZES

MAIN='609a143a389f109c630f5b96b0b9ff3f30bb829e'
BEFORE='c3c25072d5842177fdf64de3389544c25aa46fd1d821230ef1d611e4b06ba964'
AFTER='0b3d9414a548f0749655678f3d107b5bd40e3adc7ab8c3864478b43138eb1061'
SUCCESSOR='9bcf63c7aa66d1aeb2de920bf9de4d99cf135366821fefd35bd080e8178bb8d1'


def build(main,prior):
    selected=json.loads((main/'research/cell_system_review_20261229/typed_integration/FINAL_SOURCE.json').read_bytes())
    provided={}
    for key,pin in sorted(selected.items()):
        need(key.startswith('codex-rs/hepta-neuron/src/') and '..' not in key,'source root')
        raw=(main/key).read_bytes()
        need(sha(raw)==pin['sha256'] and blob_id(raw)==pin['git_blob'],'source digest')
        provided[key.removeprefix('codex-rs/')]=raw.decode()
    base={**BASE,**{k:blob_id(v.encode()) for k,v in provided.items()}}
    need(len(provided)==25 and len(base)==177 and index_id(base)==BEFORE,'fixed upstream')
    rec=json.loads((prior/'REBASE.json').read_bytes())
    body=(prior/'SUCCESSOR.patch').read_bytes()
    need(rec['before']==BEFORE and rec['main']==MAIN and rec['index_sha256']==AFTER,'intermediate')
    need(rec['patch_sha256']==sha(body)==SUCCESSOR and len(rec['files'])==6,'successor')
    intermediate={**base,**{k:v['tree'] for k,v in rec['files'].items()}}
    need(index_id(intermediate)==AFTER,'successor identity')
    old=provided[PLACE]
    cell=old+'\n#[path = "cell_next_snapshot.rs"]\nmod next_snapshot;\n'
    need(intermediate[PLACE]==blob_id(cell.encode()),'test parent')
    current=generate()[0]
    rust=(HERE.parent/'int01_host_20261229/physical.rs').read_text()
    delta=once(body.decode(),diff(PLACE,old,cell),diff(PLACE,old,cell+MARKER))+diff(NEW,'',rust)
    files=dict(rec['files'])
    for name,value in [(PLACE,cell+MARKER),(NEW,rust)]:
        got=blob_id(value.encode())
        need(got==current['files'][name]['tree'],'common physical interface')
        files[name]=dict(main=base.get(name),tree=got,sha256=sha(value.encode()))
    final={**base,**{k:v['tree'] for k,v in files.items()}}
    tree=dict(main=MAIN,robust=rec['robust'],before=BEFORE,qualified_parent=AFTER,
              tree_files=len(final),files=files,index_sha256=index_id(final),patch_sha256=sha(delta.encode()))
    return base,provided,tree,delta.encode()


def harness(repo):
    src=script(repo,COLD,None,True).decode().split('\nbase=bz2.decompress(')[0]
    src=once(src,"    use_shm=may_use_shm()",'''    use_shm=may_use_shm()
    ensure(use_shm,"tmpfs required for replay")''')
    a=src.index('    listed=sorted(re.findall')
    b=src.index('"""Offline qualification',a)
    src=src[:a]+'''    out,info=run_selected(binary,work,listing)
    info['build_seconds']=build_seconds
    return out,compiled.stderr,info


'''+(HERE.parent/'int01_host_20261229/specific.py').read_text()+'\n'+src[b:]
    src=once(src,"        ensure(passed==sum(x[1]=='ok' for x in tests) and not failed and not filtered,'test count')",
             "        ensure(passed==1 and failed==ignored==measured==0 and filtered==332,'one test')")
    src=once(src,"        ensure(len(focused)>=20 and any('mixed_reopen_preserves' in x for x in focused),'coverage')",
             "        ensure(focused==[CASE],'actual mixed case')")
    return src


def emit(repo,main,prior,explicit=None):
    base,sources,tree,delta=build(main,prior)
    stream,_=evidence(repo,SIZES)
    need(sha(stream)=='c0b585541c6a46c59e16d533999c7c9e245fecdafaab59e38fff574c0eefda64','same evidence')
    src=harness(repo)
    for name,data in [('base',canonical(base)),('meta',canonical(tree)),('delta',delta),
                      ('files',canonical(sources)),('DATA',stream)]:
        src+='\n'+name+'=bz2.decompress(base64.b64decode('+repr(base64.b64encode(bz2.compress(data)))+',validate=True))\n'
        src+='ensure(sha('+name+')=='+repr(sha(data))+','+repr('transport '+name)+')\n'
    src+='\nCASE='+repr(RUST_CASE)+'\n'
    if explicit:
        src+='roots=[Path('+repr(str(explicit.resolve()))+')]\n'
    else:
        src+="roots=[p/'codex-rs' for p in sorted(Path.home().glob('hepta*')) if (p/'codex-rs/hepta-neuron').is_dir()]\n"
    src+='invoke(json.loads(base),json.loads(meta),delta,roots,json.loads(files))\n'
    compile(src,'main-cj03-replay','exec')
    return tree,src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('repo','main','prior','output'):
        p.add_argument(name,type=Path)
    p.add_argument('--direct',action='store_true')
    p.add_argument('--stage',action='store_true')
    a=p.parse_args()
    tree,job=emit(a.repo,a.main,a.prior,a.main/'codex-rs' if a.direct else None)
    if a.stage:
        (OUT/'TREE.json').write_text(json.dumps(tree,indent=2)+'\n')
    need(tree==json.loads((OUT/'TREE.json').read_bytes()),'final')
    with a.output.open('xb') as h:
        h.write(job)
    print(tree['index_sha256'],tree['patch_sha256'],len(job),sha(job))
