"""Net public files from the H26 candidate. No writes to any checkout."""
from pathlib import Path
from hashlib import sha256
import json
import modify
import replay
import postrun
from modify import HERE,KEYS,port

def export(roots,directory,index,stage='J'):
    if stage=='J':
        sig,src,h,ich,ch,_,_,_=replay.compute(roots)
        result=ich|ch
    elif stage=='K':
        sig,src,h,result,_=postrun.compute(roots)
    else:raise ValueError('invalid stage')
    assert sig==json.loads((HERE/(stage+'.json')).read_bytes())
    before=src|h
    assert len(result)==(4 if stage=='J' else 5) and len(h|result)==17+len(result)
    manifest=[]
    assert not index.exists() and not index.is_symlink()
    directory.mkdir(mode=0o700)
    for path,body in sorted(result.items()):
        assert path in before and path.endswith('.rs')
        assert path.startswith((port.A,port.W)) and '..' not in Path(path).parts
        raw,old=body.encode(),before[path].encode()
        assert old!=raw and b'\0' not in raw and port.blob(raw)==sig['git_blobs'][path]
        file=directory/path
        file.parent.mkdir(parents=True,exist_ok=True)
        with file.open('xb') as out:out.write(raw)
        assert file.read_bytes()==raw
        manifest.append(dict(path=path,operation='modify',mode='100644',
             old_git_sha=port.blob(old),old_bytes=len(old),new_git_sha=port.blob(raw),new_bytes=len(raw),
             sha256=sha256(raw).hexdigest()))
    record=dict(original_main=sig['base'],base_rust_tree=modify.BASE,target_rust_tree=sig['candidate_tree'],
                files=manifest,net_files=len(result),net_new=0,net_replaced=len(result),byte_total=sum(x['new_bytes'] for x in manifest))
    with index.open('x') as out:out.write(json.dumps(record,sort_keys=True,indent=2)+'\n')
    return record

if __name__=='__main__':
    p=modify.roots_parser()
    p.add_argument('directory',type=Path)
    p.add_argument('index',type=Path)
    p.add_argument('--stage',choices=('J','K'),default='J')
    a=p.parse_args()
    record=export({k:getattr(a,k) for k in KEYS},a.directory,a.index,a.stage)
    print(record['target_rust_tree'],record['byte_total'],sha256(a.index.read_bytes()).hexdigest())
