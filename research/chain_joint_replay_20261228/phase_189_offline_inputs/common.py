"""Shared labels and input verification for this isolated strict Bazel run."""
from pathlib import Path
import hashlib, os, stat, json, subprocess as sp, shutil, re, tomllib
D=Path(__file__).resolve().parent
R=D.parents[1]
B=R/'step20/strict'
W=R/'step12-warm'
P=B/'pair57'
J=R/'step151-main/joint'
C=P/'consumer'
S=D/'src'
U=R/'step49/chain/public85'
BZ=R/'step05/tools/bazel-9.2.0-linux-x86_64'
REG=P/'registry59'
GC=P/'gitconfig58'
PKGS=('hepta-fleet','hepta-neuron','hepta-agentd','hepta-infer-worker-host')
PRIVATE='8838165a075d923103098eff8438a61e64bfbfdd'
EXPECTED='15075b208bc4e39fe034aced83775f62954987c5'
PUBLIC='878b8f9bbdd03b642ff9745283126232fa83210e'
UPTREE='e8c27b7b1dc739044b3caece4ee346994e826513'
CRATES=('trnm-crypto-primitives','trnm-protocol','trnm-release-bundle')
MANIFESTS=('trillionnium/Cargo.toml',)+tuple('trillionnium/crates/'+x+'/Cargo.toml'for x in CRATES)
LOCKS={'MODULE.bazel.lock':'8e79248692971fec2e3f1bf04b70110286eaf17cc3a64537361bdae4ac47fd71','codex-rs/Cargo.lock':'73bf08bad9cbc84754a5b67d11fc85128ddb7161a859f33d3148cc4f85df82d0'}
DISTS=(W/'distdir',P/'cargo/registry/cache/index.crates.io-1949cf8c6b5b557f',B/'dist45',B/'dist98')
CACHE=D/'cache/content_addressable/sha256'
def need(c,label):
    if not c:raise RuntimeError(label)
def shex(data):return hashlib.sha256(data).hexdigest()
def sh(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(p,data):
    if p.is_file():
        need(p.read_bytes()==data,p.name+' prior content')
        return
    with p.open('xb')as f:f.write(data)
def jsonout(name,value):write(D/name,(json.dumps(value,sort_keys=True,indent=1)+'\n').encode())
def git(root,*args):
    return sp.check_output(['git','--no-optional-locks',*args],cwd=root,
        env=dict(os.environ,GIT_ALLOW_PROTOCOL='file',GIT_NO_LAZY_FETCH='1',GIT_TERMINAL_PROMPT='0',GIT_OPTIONAL_LOCKS='0'))
def obj(t,b):return hashlib.sha1(t.encode()+b' '+str(len(b)).encode()+b'\0'+b).digest()
def tree(d):
    def entry(k):
        mode,h=('40000',tree(d[k]))if isinstance(d[k],dict)else d[k]
        return mode.encode()+b' '+k+b'\0'+h
    return obj('tree',b''.join(entry(k)for k in sorted(d,key=lambda k:k+b'/'if isinstance(d[k],dict)else k)))
def source(root,copy=False):
    idx=git(root,'ls-files','--stage','-z').rstrip(b'\0').split(b'\0')
    d={};rows={}
    for row in idx:
        head,path=row.split(b'\t',1);mode,oid,stage=head.decode().split()
        need(stage=='0'and mode in ['100644','100755','120000'],'index record')
        x=d;parts=path.split(b'/')
        need(not any(t in (b'',b'.',b'..')for t in parts),'relative path')
        for k in parts[:-1]:x=x.setdefault(k,{})
        x[parts[-1]]=(mode,bytes.fromhex(oid))
        rows[path.decode()]=[mode,oid]
    actual=tree(d).hex()
    if copy:
        need(actual==EXPECTED,'source tree')
        S.mkdir(exist_ok=True)
        for key,(mode,oid)in rows.items():
            p=root/key
            dest=S/key
            data=os.readlink(p).encode()if mode=='120000'else p.read_bytes()
            need(obj('blob',data).hex()==oid,'original bytes '+key)
            dest.parent.mkdir(exist_ok=True,parents=True)
            if mode=='120000':
                need(data==b'COPYING'and key=='codex-rs/vendor/bubblewrap/LICENSE','known relative symlink')
                if not dest.is_symlink():os.symlink(data.decode(),dest)
            else:
                need(not p.is_symlink() and p.is_file(),'ordinary file')
                write(dest,data);dest.chmod(0o755 if mode=='100755'else 0o644)
    return actual,rows
def verify_copy(rows):
    files={str(p.relative_to(S))for p in S.rglob('*')if p.is_symlink()or not p.is_dir()}
    need(files==set(rows),'only indexed files')
    for key,(mode,oid)in rows.items():
        p=S/key
        method='120000'if p.is_symlink()else ('100755'if p.stat().st_mode&0o111 else '100644')
        data=os.readlink(p).encode()if p.is_symlink()else p.read_bytes()
        need(method==mode and obj('blob',data).hex()==oid,'copied source '+key)
    need({key:sh(S/key) for key in LOCKS}==LOCKS,'two pinned locks')
def public():
    need(git(U,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()==[PUBLIC,UPTREE],'public commit')
    pf=sp.check_output(['bash','scripts/project-preflight.sh','--dev'],cwd=U,
        env=dict(os.environ,GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='file',GIT_NO_LAZY_FETCH='1',PYTHONDONTWRITEBYTECODE='1'))
    x=json.loads(pf);need(x['result']=='PASS'and x['packages']==26 and x['mode']=='--dev','public dependency preflight')
    return {n:git(U,'cat-file','blob',PUBLIC+':'+n)for n in MANIFESTS},shex(pf)
def tree_copy():
    h,rows=source(J);need(h==EXPECTED,'unchanged indexed tree');verify_copy(rows);return h
