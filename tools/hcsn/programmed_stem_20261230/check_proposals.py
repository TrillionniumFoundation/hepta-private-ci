"""Rebuild the pinned Rust HCU1 codec offline and compare untouched action bytes."""
from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from compiled_use import propose, verify

HERE = Path(__file__).resolve().parent
PINS = {
    "hepta-compiled-use/src/action.rs":"e5d7c0dde645d12f4ff9e885d4c39434b57e482003a8568af3466050e00dbfe8",
    "hepta-compiled-use/src/lib.rs":"f2a95c611893cbe576a31cf3fa33c4a47e7713726defc40c5c86eacca99439fe",
    "hepta-compiled-use/src/tests.rs":"ce550432cb93fe6d91690b05b94618d47226fd2a3cfd2f9bcc8e767f6bcdce98",
    "hepta-types/src/bounded.rs":"5907602ef8128b3237991e737e2fc687eb5ac9c716505cc7d884eed9523ea2a9",
    "hepta-types/src/digest.rs":"76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1",
    "hepta-types/src/identity.rs":"b3a20bdfa31e21380c29b3061a77c9aa552fa0d4ac8a1f7b5f51f2854d31cc9d",
}
ACTIONS = (('Click',hashlib.sha256(b'element').digest(),3,4),('ReadAccessibilityTree',),
           ('TypeText','数字 7'),('Scroll',-2**31),('CaptureRegion',-1,2**31-1,4096,4096),
           ('TypeText','x'*160))
# The literal grant is from the upstream unit tests. It confers no privileges.
FIXTURE = (7,hashlib.sha256(b'grant').digest(),31)


def check(ok):
    if not ok:
        raise AssertionError('ABI mismatch')


def rejection(fn,*args):
    try:
        fn(*args)
    except ValueError:
        return 1
    raise AssertionError('unexpected acceptance')


def python_checks():
    p = propose(ACTIONS,*FIXTURE)
    check(verify(p,*FIXTURE)==ACTIONS)
    mutations = 0
    for idx,b in enumerate(p.frames):
        check(len(b)==256)
        for j in range(256):
            edited = bytearray(b)
            edited[j]^=1
            frames = p.frames[:idx]+(bytes(edited),)+p.frames[idx+1:]
            mutations += rejection(verify,replace(p,frames=frames),*FIXTURE)
    negative = 0
    for a in [(), (('Scroll',0),)*65, (('Click',bytes(32),0,0),),
              (('Click',FIXTURE[1],2**31,0),),(('Click',FIXTURE[1],0,-2**31-1),),
              (('Scroll',True),),(('Scroll',-2**31-1),),(('Scroll',2**31),),
              (('TypeText',''),),(('TypeText','x'*161),),(('TypeText','数'*54),),
              (('CaptureRegion',0,0,0,1),),(('CaptureRegion',0,0,1,0),),
              (('CaptureRegion',0,0,4096,4097),),(('CaptureRegion',0,0,-1,1),),
              (('ReadAccessibilityTree',1),),(('unsupported',),)]:
        negative += rejection(propose,a,*FIXTURE)
    for current in [(0,FIXTURE[1],31),(2**64,FIXTURE[1],31),(True,FIXTURE[1],31),
                    (8,FIXTURE[1],31),(7,bytes(32),31),(7,bytes([1])*32,31),
                    (7,FIXTURE[1],32),(7,FIXTURE[1],-1),(7,FIXTURE[1],0),
                    *[(7,FIXTURE[1],31^(1<<i)) for i in range(5)]]:
        negative += rejection(verify,p,*current)
    for q in [replace(p,authority='not-deny-all'),replace(p,proposal_digest=bytes(32)),
              replace(p,frames=p.frames[::-1]),replace(p,frames=p.frames[:1]*2),
              replace(p,frames=(p.frames[0][:-1],))]:
        negative += rejection(verify,q,*FIXTURE)
    check(len(propose([('ReadAccessibilityTree',)]*64,*FIXTURE).frames)==64)
    return p,mutations,negative


def original(root, work):
    for file,pin in PINS.items():
        b = (root/file).read_bytes()
        check(hashlib.sha256(b).hexdigest()==pin)
        f = work/file
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(b)
    t = work/'hepta-types'
    c = work/'hepta-compiled-use'
    (t/'src/lib.rs').write_text('mod bounded; mod identity; mod digest;\n'
                                  'pub use bounded::*; pub use identity::*; pub use digest::*;\n')
    def manifest(name,dep):
        return f'[package]\nname="codex-{name}"\nversion="0.0.0"\nedition="2024"\n[dependencies]\n{dep}\n'
    (t/'Cargo.toml').write_text(manifest(t.name,'sha2="=0.10.9"'))
    (c/'Cargo.toml').write_text(manifest(c.name,'codex-hepta-types={path="../hepta-types"}'))
    (c/'src/main.rs').write_bytes((HERE/'proposal_probe.rs').read_bytes())
    env = dict(os.environ,CARGO_TARGET_DIR=str(work/'target'),CARGO_NET_OFFLINE='true')
    env['PATH']=str(Path.home()/'.cargo/bin')+os.pathsep+env.get('PATH','')
    def call(*args):
        return subprocess.check_output(args,cwd=c,env=env,text=True,timeout=100)
    version = call('rustc','--version').strip()
    tests = call('cargo','test','--offline','--quiet','--lib')
    summary = next(s for s in tests.splitlines() if s.startswith('test result:'))
    lines = call('cargo','run','--offline','--quiet').splitlines()
    return lines,summary,version


def main(root):
    p,mutations,negative = python_checks()
    with tempfile.TemporaryDirectory(prefix='hcsn-proposal-') as tmp:
        lines,tests,version = original(Path(root),Path(tmp))
    expected = [f.hex() for f in p.frames]+[p.proposal_digest.hex(),str(mutations)]
    check(lines==expected)
    return dict(schema='hepta.hcu1.offline-proposal-check.v1',
                commit='cd79f5edd17f6e50c24c00702c6d1b12644d28ad',rust_sources=PINS,
                local_sources={s:hashlib.sha256((HERE/s).read_bytes()).hexdigest()
                               for s in ['compiled_use.py','check_proposals.py','proposal_probe.rs']},
                rustc=version, rust_unit_tests=tests, sha2='0.10.9', prod_startup=False,
                scope='Unchanged Rust codec and unit tests, three original type modules, isolated manifests',
                frames=len(p.frames), matched_bytes=sum(map(len,p.frames)), opcodes=[f[6] for f in p.frames],
                proposal_sha256=p.proposal_digest.hex(),frame_sha256=[hashlib.sha256(f).hexdigest() for f in p.frames],
                rejected_one_bit_per_byte_per_implementation=mutations,python_other_rejections=negative,
                fixture='upstream digest of grant in tests.rs', authority=p.authority,device_effects=0)


if __name__=='__main__':
    print(json.dumps(main(sys.argv[1]),sort_keys=True,indent=2))
