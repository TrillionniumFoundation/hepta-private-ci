"""Qualify the selected text slice only, offline in a fresh Cargo workspace."""
from pathlib import Path
from hashlib import sha1, sha256
import argparse
import base64
import bz2
import json
import os
import shutil
import subprocess
import tempfile

PIN = 'dea4a3fed3887aa7f1553fde7694a9278bab8b239d0748c3d36d5b45cf7775e1'

def pinned(root, here, handoff=False):
    data = (here/'slice.json').read_bytes()
    if sha256(data).hexdigest()!=PIN:
        raise ValueError('changed source list')
    contents = {}
    for p, oid in json.loads(data).items():
        b=(root/'codex-rs'/p).read_bytes()
        if sha1(b'blob %d\0'%len(b)+b).hexdigest()!=oid:
            raise ValueError(p)
        contents[p]=b.decode()
    for f in ('selected_request.rs','selected_tests.rs'):
        contents[f]=(here/f).read_bytes().decode()
    if handoff:
        for f in ('ordinary_run.rs','channel_tests.rs'):
            contents[f]=(here/f).read_bytes().decode()
    return contents


def prepare(inputs):
    result = dict(inputs)
    k='hepta-context-compiler/src/lib.rs'
    src=inputs[k]
    result[k]=(src[:src.index('mod candidate_bound;')]+
        '\n'.join(row for row in src.splitlines() if row=='mod requirements;' or row.startswith('pub use requirements::'))+
        '\n'+src[src.index('const MAX_ITEMS:'):])
    k='hepta-prompt-optimizer/src/lib.rs'
    src=inputs[k]
    result[k]=src[:src.index('pub mod canonical;')]+src[src.index('const MAX_CANDIDATES:'):]
    for crate in ('types','context-compiler','prompt-optimizer'):
        result['hepta-'+crate+'/Cargo.toml']=(
            '[package]\nname="codex-hepta-'+crate+'"\nversion="0.0.0"\nedition="2024"\n[dependencies]\n'+
            ('sha2="=0.10.9"\n' if crate=='types' else 'codex-hepta-types={path="../hepta-types"}\n'))
    result['Cargo.toml']=(
        '[package]\nname="int02-component"\nversion="0.0.0"\nedition="2024"\n[dependencies]\n'+
        ''.join('codex-hepta-'+c+'={path="hepta-'+c+'"}\n' for c in ('types','context-compiler','prompt-optimizer')))
    result['src/lib.rs']='#![forbid(unsafe_code)]\nmod selected_request;\n'
    result['src/selected_request.rs']=result.pop('selected_request.rs')+'\n#[cfg(test)]\n#[path="selected_tests.rs"]\nmod tests;\n'
    result['src/selected_tests.rs']=result.pop('selected_tests.rs')
    if 'ordinary_run.rs' in result:
        ordinary=result.pop('ordinary_run.rs')
        sender=ordinary[ordinary.index('pub(crate) struct SelectedWork'):ordinary.index('pub(crate) struct PolicyStage')]
        result['src/selected_request.rs']+='\nuse tokio::sync::oneshot;\n'+sender
        result['src/selected_tests.rs']+='\n'+result.pop('channel_tests.rs')
        result['Cargo.toml']+='tokio={version="1",features=["sync"]}\n'
    return result


def execute(inputs):
    files=prepare(inputs)
    sig=sha256(json.dumps(files,separators=(',',':'),sort_keys=True).encode()).hexdigest()
    print('int02-component',len(files),sig,flush=True)
    with tempfile.TemporaryDirectory(prefix='int02-') as tmp:
        root=Path(tmp)
        if shutil.disk_usage(root).free<300*1024*1024:
            raise RuntimeError('need 300 MiB free')
        for p,data in files.items():
            f=root/p
            if not f.resolve().is_relative_to(root.resolve()):
                raise ValueError('unexpected path')
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(data.encode())
        env=dict(os.environ,CARGO_NET_OFFLINE='true',CARGO_TARGET_DIR=str(root/'target'),
                 CARGO_INCREMENTAL='0',CARGO_PROFILE_TEST_DEBUG='0',TMPDIR=tmp,
                 PATH=str(Path.home()/'.cargo/bin')+os.pathsep+os.environ.get('PATH',''))
        for cmd in (['rustc','--version'],['cargo','test','--offline','-j','1','--lib','--','--test-threads=1']):
            r=subprocess.run(cmd,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=120)
            print(r.stdout.decode(errors='replace').replace(tmp,'<TMP>'),flush=True)
            if r.returncode:
                print(r.stderr.decode(errors='replace').replace(tmp,'<TMP>').replace(str(Path.home()),'<HOME>')[-2700:])
                raise SystemExit(r.returncode)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('checkout',type=Path)
    parser.add_argument('--emit',type=Path)
    parser.add_argument('--handoff',action='store_true')
    args=parser.parse_args()
    content=pinned(args.checkout,Path(__file__).resolve().parent,args.handoff)
    if args.emit:
        # Only for moving the same public inputs to a separate offline executor.
        encoded=base64.b64encode(bz2.compress(json.dumps(content).encode())).decode()
        script=Path(__file__).read_text().split("if __name__==")[0]
        with args.emit.open('x') as f:
            f.write(script+'\nexecute(json.loads(bz2.decompress(base64.b64decode("'+encoded+'"))))\n')
    else:
        execute(content)
