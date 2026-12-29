"""Generate one patched, offline test executable. Library code is byte-identical to COLD."""
from pathlib import Path
from hashlib import sha256
import argparse
import base64
import bz2
import difflib
import json
import re
import tempfile
import sys

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_host_20261229'
sys.path.insert(0,str(HERE.parent/'int01_20261229'))
from port import BASE,ROOT,read,need,once,RECORD
from job import index_id,blob_id,sha
from emit import script

COLD=RECORD/'COLD'
PLACE=ROOT+'cell_mixed_journal_tests.rs'
NEW=ROOT+'physical.rs'
RUST_CASE='cell_journal::tests::temporal::mixed::physical::consume_actual_twogeneration_frames_through_typed_cell_journals'
PIN='582b6f2ed6112bc30c3e4b54310754810afc7154f7686cc3e26f335750c9893b'
MARKER='\n#[path = "physical.rs"]\nmod physical;\n'


def diff(key,old,new):
    path='codex-rs/'+key
    header=f'diff --git a/{path} b/{path}\n'+('' if old else 'new file mode 100644\n')
    return header+''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),
                          fromfile='a/'+path if old else '/dev/null',tofile='b/'+path))


def generate():
    tree=json.loads((COLD/'TREE.json').read_bytes())
    patch=(COLD/'COMMON.patch').read_bytes()
    need(tree['index_sha256']==PIN and tree['patch_sha256']==sha(patch)
         =='da76344a5e39079bbfc129f1be787ab9c319b8fee30ce6847fca61f4a05561ba','COLD')
    pieces=re.split(r'(?=^diff --git )',patch.decode(),flags=re.M)[1:]
    files=dict(zip(sorted(tree['files']),pieces,strict=True))
    old=''.join(line[1:] for line in files[PLACE].splitlines(True)[5:])
    need(blob_id(old.encode())==tree['files'][PLACE]['tree'] and files[PLACE]==diff(PLACE,'',old),'host module')
    code=(HERE/'physical.rs').read_text()
    need(NEW not in BASE and NEW not in files and 'mod physical;' not in old,'scope')
    extra=diff(PLACE,old,old+MARKER)+diff(NEW,'',code)
    for k,data in [(PLACE,old+MARKER),(NEW,code)]:
        files[k]=diff(k,'',data)
        content=data.encode()
        meta=tree['files'].setdefault(k,dict(main=None,robust=None))
        meta.update(tree=blob_id(content),sha256=sha(content),size=len(content))
    patch=''.join(files[name] for name in sorted(files)).encode()
    index={**BASE,**{name:meta['tree'] for name,meta in tree['files'].items()}}
    tree.update(index_sha256=index_id(index),tree_files=len(index),patch_sha256=sha(patch))
    need(len(index)==180,'profile')
    return tree,patch,extra


def stage():
    tree,patch,extra=generate()
    (OUT/'TREE.json').write_text(json.dumps(tree,indent=2)+'\n')
    (OUT/'EXTRA.patch').write_text(extra)
    print('index',tree['index_sha256'],'full delta',sha(patch),'increment',sha(extra.encode()))


def render(repo,lib,data,explicit=None):
    tree,patch,extra=generate()
    need(json.loads((OUT/'TREE.json').read_bytes())==tree and (OUT/'EXTRA.patch').read_text()==extra,'generated tree')
    key=ROOT+'lib.rs'
    with tempfile.TemporaryDirectory() as raw:
        root=Path(raw)
        (root/'TREE.json').write_bytes((OUT/'TREE.json').read_bytes())
        (root/'COMMON.patch').write_bytes(patch)
        src=script(repo,root,{key:read(lib,BASE[key])},True).decode()
    src=once(src,"    use_shm=may_use_shm()",'''    use_shm=may_use_shm()
    ensure(use_shm,"tmpfs required for replay")''')
    a=src.index('    listed=sorted(re.findall')
    b=src.index('"""Offline qualification',a)
    src=src[:a]+'''    out,info=run_selected(binary,work,listing)
    info['build_seconds']=build_seconds
    return out,compiled.stderr,info


'''+(HERE/'specific.py').read_text()+'\n'+src[b:]
    src=once(src,"        ensure(passed==sum(x[1]=='ok' for x in tests) and not failed and not filtered,'test count')",
             "        ensure(passed==1 and failed==ignored==measured==0 and filtered==332,'one test')")
    src=once(src,"        ensure(len(focused)>=20 and any('mixed_reopen_preserves' in x for x in focused),'coverage')",
             "        ensure(focused==[CASE],'actual mixed case')")
    footer='\nDATA=bz2.decompress(base64.b64decode('+repr(base64.b64encode(bz2.compress(data)))+',validate=True))\n'
    footer+='ensure(sha(DATA)=='+repr(sha(data))+',"transport stream")\nCASE='+repr(RUST_CASE)+'\n'
    src=once(src,'invoke(json.loads(base),',footer+'invoke(json.loads(base),')
    if explicit:
        a=src.index("roots=[p/'codex-rs' for p in sorted")
        b=src.index('DATA=bz2.decompress(',a)
        src=src[:a]+'roots=[Path('+repr(str(explicit.resolve()))+')]\n'+src[b:]
    compile(src,'offline-hosted-evidence','exec')
    return src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stage',action='store_true')
    for key in ('repo','lib','stream','output','codex-rs'):
        p.add_argument('--'+key,type=Path)
    a=p.parse_args()
    if a.stage:
        stage()
    elif a.stream and a.lib and a.repo and a.output:
        src=render(a.repo,a.lib,a.stream.read_bytes(),a.codex_rs)
        with a.output.open('xb') as handle:
            handle.write(src)
        print(len(src),sha(src))
    else:
        p.error('use --stage or supply four job arguments')
