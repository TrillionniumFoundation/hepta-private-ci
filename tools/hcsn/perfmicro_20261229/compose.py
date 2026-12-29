"""Reproduce the 131 point local-only diagnostic from pinned 39 point sources."""
import ast
from base64 import b64decode, b64encode
from hashlib import sha256
import json
import lzma
from pathlib import Path
import sys
import augment

HERE=Path(__file__).resolve().parent
RUNTIME='009285b0f5556390ca0af799e5dd701fb5a9384f'
PREV='2dc22900727997967d89dcae010c09b70a6dfd0b'
PUBLIC='ab87d5f02570dba8c1ce3901ff7e3648a93699dc'
ASSEMBLER='27336e51a5c3e30fc6e016b4f388d0bb5e4dfe0a4d9fdf2d0945a47bf08abdb1'
BUILDER='a716c4b8217e424d606007bd87814781feb6c2758ff80fe4c196be017d8c040e'
RESTORE='4ee6c49efbc5826695c2c8c3ad376c0741383d5ccbe5a3df4c61edd3082882de'
def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(data):
    return sha256(data).hexdigest()
def enc(data):
    return b64encode(data).decode()
def dec(s):
    return b64decode(s,validate=True)
def change(s,old,new):
    require(s.count(old)==1,'drift '+old[:26])
    return s.replace(old,new)
def extract(s):
    [payload]=[n.value.value for n in ast.parse(s).body if isinstance(n,ast.Assign)
               and n.targets[0].id=='PAYLOAD']
    return payload,json.loads(lzma.decompress(dec(payload)))

def compose(repo,generated,root,table,builder2,dest):
    require(__debug__,'assertions disabled')
    driver=repo/'tools/hcsn/perfpath_20261229'
    require(sha((driver/'assemble.py').read_bytes())==ASSEMBLER,'assembler')
    sys.path.insert(0,str(driver))
    from assemble import git,inventory,tree
    original=json.loads((repo/'research/hcsn_perfruntime_20261229/assembly.json').read_bytes())
    for name,pin in original['files'].items():
        require(sha((generated/name).read_bytes())==pin,'driver '+name)
    restore=(generated/'restore.py').read_text()
    require(sha(restore.encode())==RESTORE and sha(builder2.read_bytes())==BUILDER,'input')
    payload,bundle=extract(restore)
    files={p:dec(v) for p,v in bundle['patch'].items()}
    inv=inventory(table)
    def apply():
        for k,v in files.items():
            require(inv[k][0]=='100644','mode')
            inv[k]=('100644',git('blob',v))
        return tree(inv)
    require(tree(inv)==PUBLIC and apply()==RUNTIME and len(files)==3,'prior trees')
    extra={}
    for name in (augment.AUTH,augment.CARGO,augment.TERMINAL):
        data=(root/'codex-rs'/name).read_bytes()
        require(inv[name][1]==git('blob',data),'public source '+name)
        files[name]=augment.apply(name,data.decode()).encode()
        extra['codex-rs/'+name]=sha(files[name])
    owner=augment.OWNER
    old=sha(files[owner])
    files[owner]=augment.apply(owner,files[owner].decode()).encode()
    trial=apply()
    require(trial not in (RUNTIME,PUBLIC,PREV),'distinct')
    bundle['patch']={p:enc(v) for p,v in files.items()}
    more=bundle['extra']
    def edit(name,changes):
        unit=more['protocol/'+name]
        s=dec(unit[1]).decode()
        for a,b in changes: s=change(s,a,b)
        if name=='nanos.py':
            s+='\n\n'+(HERE/'detail.py').read_text()
        compile(s,name,'exec')
        unit[1]=enc(s.encode())
    prefix='    check(git("diff", "--name-only", PINS["base_tree"], revision).splitlines()'
    additions='    additional = '+repr(extra)+'\n    check(all(sha(tree / p)==v for p,v in additional.items()),"detail overlay")\n'
    edit('prepare130.py',[(old,sha(files[owner])),(RUNTIME,trial),(prefix,additions+prefix),
                          ('[HELPER, changed, sampled]','[HELPER, changed, sampled, *additional]')])
    edit('nanos.py',[('return dict(executor=expect,','return dict(detail=decompose(logs,stages,segments), executor=expect,')])
    blob=enc(lzma.compress(json.dumps(bundle,sort_keys=True,separators=(',',':')).encode()))
    restore=change(change(change(restore,payload,blob),RUNTIME,trial),'len(patch) == 3','len(patch) == 6')
    require(len(restore.encode())<1<<20,'restore size')
    diagnostic=change((generated/'diagnostic.py').read_text(),RUNTIME,trial)
    outside=original['extra']
    require(all(sha(dec(more[k][1]))==v for k,v in outside.items()) and len(outside)==2,'extra')
    builder=change(change(builder2.read_text(),PREV,trial),'EXPECTED = {','EXPECTED = {**'+repr(outside)+',')
    seal=(generated/'seal.py').read_text()
    standalone=change(seal,'import build\n','import types\nbuild=types.ModuleType("build")\nexec('+repr(builder)+',build.__dict__)\n')
    out={'restore.py':restore,'build.py':builder,'diagnostic.py':diagnostic,'seal.py':seal,'combined_seal.py':standalone}
    for name,s in out.items():compile(s,name,'exec')
    dest.mkdir(mode=0o700)
    for name,s in out.items():
        with (dest/name).open('xb') as w:w.write(s.encode())
    hashes={k[9:]:sha(dec(v[1])) for k,v in more.items() if k.startswith('protocol/')}
    return dict(public=PUBLIC,previous=RUNTIME,trial=trial,prior_build=BUILDER,
        rust={k:sha(v) for k,v in files.items()}, extra=outside,
        files={k:sha(v.encode()) for k,v in out.items()},sizes={k:len(v.encode()) for k,v in out.items()},
        scripts_sha=sha((json.dumps(hashes,sort_keys=True,separators=(',',':'))+'\n').encode()),
        qualification=False,agentd_measurements=0)
if __name__=='__main__':
    print(json.dumps(compose(*(Path(x).resolve() for x in sys.argv[1:])),sort_keys=True,indent=2))
