"""Export only the 20 net UTF-8 changes to an empty folder. Never write a checkout."""
import argparse
from pathlib import Path
from hashlib import sha256
import json
import runtime
import port
import verify_h
import current
from runtime import combined
HERE=Path(__file__).resolve().parent

def export(roots,dst,index):
    if not __debug__:raise ValueError('assertions required')
    src=runtime.load(roots)['main']
    h=runtime.patch(roots)
    verify_h.proof(roots,src,combined.change(roots),h)
    current.neuron_files(roots['latest'],roots['current'])
    data=json.loads((HERE/'current.json').read_bytes())
    pins=json.loads((HERE/'H.json').read_bytes())
    assert len(h)==20 and {p:port.blob(t.encode()) for p,t in h.items()}==pins['git_blobs']
    manifest=[]
    for p,text in sorted(h.items()):
        assert p.startswith(('codex-rs/hepta-agentd/src/','codex-rs/hepta-infer-worker-host/src/'))
        assert Path(p).suffix=='.rs' and '..' not in Path(p).parts
        new=text.encode()
        old=src[p].encode() if p in src else None
        assert old!=new and b'\0' not in new
        manifest.append(dict(path=p,operation='add' if old is None else 'modify',mode='100644',
            old_git_sha=None if old is None else port.blob(old),old_bytes=0 if old is None else len(old),
            new_git_sha=port.blob(new),new_bytes=len(new),sha256=sha256(new).hexdigest()))
    assert sum(item['operation']=='add' for item in manifest)==6
    record=dict(base=data['revision'],base_tree=data['root'],base_rust_tree=data['rust'],
                target_rust_tree=data['with_h'],files=manifest,net_files=len(manifest),
                net_new=6,net_replaced=14,byte_total=sum(m['new_bytes'] for m in manifest))
    if index.exists() or index.is_symlink():raise ValueError('new index path required')
    dst.mkdir(mode=0o700)
    for item in manifest:
        f=dst/item['path']
        f.parent.mkdir(parents=True,exist_ok=True)
        with f.open('xb') as out:out.write(h[item['path']].encode())
        assert port.blob(f.read_bytes())==item['new_git_sha']
    assert len([p for p in dst.rglob('*') if p.is_file()])==20
    with index.open('x') as f:f.write(json.dumps(record,sort_keys=True,indent=2)+'\n')
    print(record['target_rust_tree'],record['net_files'],record['byte_total'],sha256(index.read_bytes()).hexdigest())

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest','current']:p.add_argument(k,type=Path)
    p.add_argument('directory',type=Path)
    p.add_argument('index',type=Path)
    a=p.parse_args()
    export({k:getattr(a,k) for k in [*port.REVISIONS,'latest','current']},a.directory,a.index)
