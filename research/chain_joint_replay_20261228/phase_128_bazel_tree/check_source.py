"""Read a previously staged checkout, without contacting a remote or invoking Bazel."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

TREE = '334b2648b39900ad350e2b0770d02f339139a8e8'
CHAIN = '047e78c0d887b9f75fff2e8b3a58612d7edad3b0'
URL = 'https://github.com/TrillionniumFoundation/Trillionnium-Chain.git'
NAMES = ['trnm-crypto-primitives','trnm-protocol','trnm-release-bundle']
FILES = ['.bazelversion','MODULE.bazel','MODULE.bazel.lock','codex-rs/Cargo.toml',
         'codex-rs/Cargo.lock','codex-rs/hepta-neuron/BUILD.bazel',
         'codex-rs/hepta-fleet/BUILD.bazel','codex-rs/hepta-fleet/Cargo.toml','defs.bzl']
sha = lambda b: hashlib.sha256(b).hexdigest()


def require(test,what):
    if not test:
        raise ValueError(what)


def oid(kind,data):
    return hashlib.sha1(kind+b' '+str(len(data)).encode()+b'\0'+data).digest()


def git_tree(entries):
    out=[]
    for name, item in entries.items():
        mode,h = (b'40000',git_tree(item)) if isinstance(item,dict) else item
        out.append((name+(b'/' if isinstance(item,dict) else b''),mode+b' '+name+b'\0'+h))
    return oid(b'tree',b''.join(record for _,record in sorted(out)))


def collect(p):
    env=dict(os.environ,GIT_OPTIONAL_LOCKS='0',GIT_ALLOW_PROTOCOL='file',GIT_NO_LAZY_FETCH='1')
    def index():
        return subprocess.check_output(['git','ls-files','-s','-z'],cwd=p,env=env)
    ix=index()
    require(ix.endswith(b'\0'),'index terminator')
    tree, ids={}, {}
    for row in ix[:-1].split(b'\0'):
        entry,path=row.split(b'\t',1)
        mode,h,stage=entry.split()
        require(stage==b'0' and path not in ids,'unmerged entry')
        ids[path]=h
        cur=tree
        parts=path.split(b'/')
        for name in parts[:-1]:
            cur=cur.setdefault(name,{})
        cur[parts[-1]]=mode,bytes.fromhex(h.decode())
    require(git_tree(tree).hex()==TREE,'staged tree')
    raw={}
    for name in FILES:
        f=p/name
        require(f.is_file() and not f.is_symlink(),'regular file')
        data=f.read_bytes()
        require(oid(b'blob',data).hex()==ids[name.encode()].decode(),'source mismatch')
        raw[name]=data
    src=lambda name:raw[name].decode()
    require(src('.bazelversion').strip()=='9.2.0','Bazel pin')
    require(json.loads(raw['MODULE.bazel.lock'])['lockFileVersion']==28,'format')
    lock=src('codex-rs/Cargo.lock')
    facts=json.loads(raw['MODULE.bazel.lock'])['facts']['@@rules_rs+//rs:extensions.bzl%crate']
    require(len([key for key in facts if URL in key])==3,'rules_rs references')
    direct=src('codex-rs/hepta-fleet/Cargo.toml').splitlines()
    require(lock.count(CHAIN)==6 and lock.count(URL)==3,'Cargo references')
    packages={}
    for name in NAMES:
        where='source = "git+'+URL+'?rev='+CHAIN+'#'+CHAIN+'"'
        block='name = "'+name+'"\nversion = "0.1.0"\n'+where
        require(lock.count(block)==1,'locked source')
        lines=[i for i,t in enumerate(direct,1) if t.startswith(name+' = ')]
        if name==NAMES[0]:
            require(not lines,'transitive source')
        else:
            require(len(lines)==1 and all(k in direct[lines[0]-1] for k in
                ['version = "=0.1.0"','git = "'+URL+'"','rev = "'+CHAIN+'"','default-features = false']),'direct dependencies')
        fact_key='git+'+URL+'?rev='+CHAIN+'#'+CHAIN+'_'+name
        require(type(facts[fact_key])==str and facts[fact_key], 'Bazel Git fact')
        packages[name]=dict(bazel_fact_key_sha256=sha(fact_key.encode()),
            bazel_fact_value_sha256=sha(facts[fact_key].encode()),lock_source_line=lock[:lock.index(block)].count('\n')+3,
            direct_manifest_line=lines[0] if lines else None,rev=CHAIN,fragment=CHAIN,version='0.1.0')
    defs=src('defs.bzl').splitlines()
    def contains(n,token):
        require(token in defs[n-1],'platform definition')
    contains(32,'WINDOWS_GNULLVM_ONLY = select({')
    contains(33,'"@llvm//constraints/windows/abi:gnullvm": []')
    contains(34,'"//conditions:default": ["@platforms//:incompatible"]')
    contains(724,'name = windows_cross_test_binary')
    contains(738,'target_compatible_with = WINDOWS_GNULLVM_ONLY')
    contains(743,'name = test_name + "-windows-cross"')
    contains(749,'target_compatible_with = WINDOWS_GNULLVM_ONLY')
    for f in (FILES[5],FILES[6]):
        require('load("//:defs.bzl", "codex_rust_crate")' in src(f),'macro')
    require(index()==ix,'changed index')
    return dict(tree=TREE,index_sha256=sha(ix),entries=len(ids),packages=packages,
        git_blob={k:ids[k.encode()].decode() for k in FILES},
        sha256={k:sha(v) for k,v in raw.items()},bazelversion_requested='9.2.0',
        lock_format=28,module_lock_exact_rev_occurrences=src('MODULE.bazel.lock').count(CHAIN),
        module_lock_name_counts={k:src('MODULE.bazel.lock').count(k) for k in NAMES},
        cross='WINDOWS_GNULLVM_ONLY',default_incompatible=True)


if __name__=='__main__':
    print(json.dumps(collect(Path(sys.argv[1])),sort_keys=True,indent=2))
