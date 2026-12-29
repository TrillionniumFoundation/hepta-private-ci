"""Only own #202 offline tree manifests, roster and complete native attempt logs."""
from pathlib import Path
import json, base64, zlib, hashlib, subprocess, os
sha=lambda data:hashlib.sha256(data).hexdigest()
w=Path.home()/'work'/'pon-joint-660e56d-a09f6a4-ce49'/'step202-client'
s=w/'source'
env=dict(PATH='/usr/local/bin:/usr/bin:/bin',HOME=str(Path.home()),TMPDIR=str(w/'tmp'),
         LANG='C.UTF-8',LC_ALL='C.UTF-8',GIT_OPTIONAL_LOCKS='0',GIT_NO_LAZY_FETCH='1',
         GIT_ALLOW_PROTOCOL='file',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_TERMINAL_PROMPT='0')
def cmd(*args):return subprocess.check_output(args,cwd=s,env=env,timeout=60)
def git(*args):return cmd('git',*args).decode().strip()
def blob_file(p):
    assert p.is_file() and not p.is_symlink()
    return p.read_bytes()
def witness(tree,names):
    nodes={}
    leaves={}
    for name in names:
        current=tree
        for part in name.split('/'):
            if current not in nodes:
                raw=cmd('git','cat-file','tree',current)
                assert hashlib.sha1(b'tree '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==current
                nodes[current]=base64.b64encode(raw).decode()
            line=git('ls-tree',current,'--',part)
            if not line:
                break
            kind,leaf=current,line.split()[2]
            if line.split()[1]=='blob':
                assert part==name.split('/')[-1]
                leaves[name]=cmd('git','cat-file','blob',leaf).decode()
                break
            assert line.split()[1]=='tree'
            current=leaf
    return dict(nodes=nodes,leaves=leaves)
parent=git('rev-parse','HEAD^{tree}')
tree=git('write-tree','--missing-ok')
names=git('diff','--cached','--name-only').splitlines()
assert parent=='bfe65a15dbffd956c818c689b3d6ba99cdd0276f' and len(names)==4
assert git('rev-parse','HEAD')=='db73cd192f57f1ed6e9f98d14e9fa1b15deb5087'
assert not git('diff','--name-only')
assert sha(blob_file(s/'trillionnium/Cargo.lock'))=='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
prev=witness(parent,names)
current=witness(tree,names)
assert all(current['leaves'][name]==blob_file(s/name).decode() for name in names)
calls=blob_file(w/'calls.jsonl')
for row in calls.splitlines():
    r=json.loads(row)
    b=blob_file(w/r['log'])
    assert r['size']==len(b)and r['sha256']==sha(b)
before=blob_file(w/'attempts.jsonl')
entries=[json.loads(r)for r in before.splitlines()]
logs={}
for r in entries:
    p=w/(r['label']+'.log')
    assert r['file']==p.name
    raw=blob_file(p)
    assert len(raw)==r['bytes'] and sha(raw)==r['output_sha256']
    logs[p.name]=raw.decode()
assert blob_file(w/'attempts.jsonl')==before
binaries={}
for r in entries:
    if r['sha256']in binaries:continue
    directory=w/('case-'+r['label'].split('-test-')[0])
    exe=directory/r['binary']
    assert sha(blob_file(exe))==r['sha256']
    binaries[r['sha256']]=cmd(str(exe),'--list','--format','terse').decode()
doc=dict(attempts=before.decode(),sha=sha(before),logs=logs,parent=parent,tree=tree,prev=prev,current=current,names=names,calls=calls.decode(),rosters=binaries)
data=json.dumps(doc,sort_keys=True).encode()
assert not any(t in data for t in [b'/home/',b'/Users/'])
archive=base64.b64encode(zlib.compress(data,9))
print('seal',len(archive),sha(archive),len(data),sha(data))
print(archive.decode())
