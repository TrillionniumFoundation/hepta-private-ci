"""Create only the 22 net K source files. No qualification-only integration test is exported."""
from pathlib import Path
from hashlib import sha256
import json
import update
from update import HERE,KEYS,port,verify_h

def describe(roots,destination=None):
    info,*_=update.compute(roots)
    assert info==json.loads((HERE/'K2.json').read_bytes())
    latest=json.loads((HERE/'latest.json').read_bytes())
    old_root=update.proof(HERE/'root.tsv')
    root=update.proof(HERE/'f272.tsv')
    assert verify_h.tree(root)==latest['root']
    diff=sorted(k for k in set(old_root)|set(root) if old_root.get(k)!=root.get(k))
    assert diff==latest['changed']==['.github','experiments','research','tools']
    assert root['codex-rs']==('040000',latest['rust'])
    assert verify_h.tree(root|{'codex-rs':('040000',info['candidate_tree'])})==latest['candidate_root']
    _,src,h,ch,_=update.postrun.compute(roots)
    files=h|ch
    assert len(files)==len(info['git_blobs'])==22
    manifest=[]
    if destination:destination.mkdir(mode=0o700)
    for p,t in sorted(files.items()):
        assert p.startswith((port.A,port.W)) and p.endswith('.rs') and '..' not in Path(p).parts
        assert not p.endswith('_tests.rs') and not p.endswith('_test_support.rs')
        raw=t.encode()
        previous=src[p].encode() if p in src else None
        assert raw!=previous and port.blob(raw)==info['git_blobs'][p] and b'\0' not in raw
        manifest.append(dict(path=p,operation='modify' if previous else 'add',mode='100644',
             old_git_sha=port.blob(previous) if previous else None,old_bytes=len(previous or b''),
             new_git_sha=port.blob(raw),new_bytes=len(raw),sha256=sha256(raw).hexdigest()))
        if destination:
            f=destination/p
            f.parent.mkdir(parents=True,exist_ok=True)
            with f.open('xb') as out:out.write(raw)
            assert f.read_bytes()==raw
    assert sum(item['operation']=='add' for item in manifest)==6
    return dict(base=latest['current'],base_tree=latest['root'],base_rust_tree=latest['rust'],
        target_rust_tree=info['candidate_tree'],target_root=latest['candidate_root'],
        files=manifest,net_files=22,net_new=6,net_replaced=16,byte_total=sum(v['new_bytes'] for v in manifest))

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('--dest',type=Path)
    a=p.parse_args()
    obj=describe({k:getattr(a,k) for k in KEYS},a.dest)
    print(json.dumps(obj,sort_keys=True,indent=2))
