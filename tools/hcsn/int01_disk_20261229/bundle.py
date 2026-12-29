"""Render the COLD study's exact test with disk-backed fixture data, leaving the Rust tree unchanged."""
import argparse
from pathlib import Path
from hashlib import sha256
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'int01_20261229'))
from emit import REPORT,script
from port import read,BASE,need,once


def render(repo,lib,explicit=None):
    key='hepta-neuron/src/lib.rs'
    src=script(repo,REPORT/'COLD',{key:read(lib,BASE[key])},True).decode()
    need(sha256(src.encode()).hexdigest()=='6e4b6bcd6587cb871057243dfa33727865e16eb1f0e0e4a76446811f869e4f9d',
         'original COLD study transport')
    src=once(src,'    use_shm=may_use_shm()',"""    use_shm=False
    ensure(media(root)[1] in FS,'disk-backed test root required')""")
    src=once(src,"        child=dict(HOME=", """        ensure(media(Path(temp))[1]==media(root)[1] in FS,'test storage')
        child=dict(HOME=""")
    src=once(src,"    print('BUILD',media(work)[1],'tmpfs_eligible',may_use_shm(),flush=True)",
             """    ensure(media(work)[1] in FS,'disk-backed build required')
    print('BUILD_DISK',media(work)[1],flush=True)""")
    a=src.index('    listed=sorted(re.findall')
    b=src.index('"""Offline qualification',a)
    src=src[:a]+'''    out,info=exact_only(binary,work,env,listing)
    info['build_seconds']=build_seconds
    return out,compiled.stderr,info


'''+(HERE/'disk_run.py').read_text()+'\n'+src[b:]
    src=once(src,"        ensure(passed==sum(x[1]=='ok' for x in tests) and not failed and not filtered,'test count')",
             "        ensure(passed==1 and failed==ignored==measured==0 and filtered==331,'one exact test')")
    src=once(src,"        ensure(len(focused)>=20 and any('mixed_reopen_preserves' in x for x in focused),'coverage')",
             "        ensure(focused==[CASE],'exact coverage')")
    if explicit:
        a=src.index("roots=[p/'codex-rs' for p in sorted")
        b=src.index('invoke(json.loads(base)',a)
        src=src[:a]+'roots=[Path('+repr(str(explicit.resolve()))+')]\n'+src[b:]
    compile(src,'disk-replay','exec')
    return src.encode()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('lib',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--codex-rs',type=Path)
    a=p.parse_args()
    source=render(a.repo,a.lib,a.codex_rs)
    with a.out.open('xb') as f:
        f.write(source)
    print(len(source),sha256(source).hexdigest())
