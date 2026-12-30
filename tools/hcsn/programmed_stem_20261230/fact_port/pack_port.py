"""Assemble the inference closure into an empty directory, excluding all evaluation data."""
from pathlib import Path
from hashlib import sha256
import sys,json
D=Path(__file__).resolve().parent
E=D.parent
sys.path.insert(0,str(E/'seed'))
from bundle import inputs
FILES={
  'action_native':'DEPENDENCIES.json probe.py',
  'fact_decision':'features.py',
  'fact_scope':'scope.py transfer.py evaluate.py clauses.txt',
  'fact_path':'model.py native.py data.py score.py graph.py edge.json match.json names.txt cues.txt',
  'fact_world':'worlds.py native_world.py support.hepta NATIVE.json',
  'stem_capacity':'bank.py LOCK.json ORIGIN.json PLAN_ZH.md params.json',
  'fact_port':'kernel.py serve.py',
}
def closure(deps,model):
    h,f=inputs()
    for k,ls in FILES.items():
        for name in ls.split():
            path='engine/'+k+'/'+name
            b=(E/k/name).read_bytes()
            if path in f:assert f[path]==b
            else:f[path]=b
    manifest=json.loads(f['engine/action_native/DEPENDENCIES.json'])
    for item in manifest['files']:
        name=item['deployed']
        need=deps/name
        assert not need.is_symlink()
        f['deps/'+name]=need.read_bytes()
    f['model.json']=model.read_bytes()
    return f
def deploy(folder,deps,model):
    folder.mkdir()
    f=closure(deps,model)
    for k,b in f.items():
        out=folder/k
        assert not Path(k).is_absolute() and '..' not in Path(k).parts
        out.parent.mkdir(exist_ok=True,parents=True)
        with out.open('xb') as stream:stream.write(b)
    d={k:sha256(b).hexdigest() for k,b in sorted(f.items())}
    raw=json.dumps(d,sort_keys=True,separators=(',',':')).encode()
    (folder/'manifest.json').write_bytes(raw)
    return dict(items=len(f),manifest=sha256(raw).hexdigest(),model=d['model.json'],payload=sum(map(len,f.values())))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(deploy(*map(Path,sys.argv[1:])),sort_keys=True))
