"""Assemble a second distribution without changing the previous paired survey."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from export import export,sha
def stage(folder,deps,model):
    note=export(folder,deps,model)
    path=folder/'manifest.json'
    data=json.loads(path.read_bytes())
    assert note['manifest']==sha(path.read_bytes())
    for module,fields in [('modal_words','__init__.py tract.py HEAD.json'),
             ('modal_voice','__init__.py source.py HEAD.json'),('modal_family','concert.py')]:
        for name in fields.split():
            b=(D.parent/module/name).read_bytes()
            k='engine/'+module+'/'+name
            t=folder/k
            t.parent.mkdir(exist_ok=True,parents=True)
            with t.open('xb') as f:f.write(b)
            data[k]=sha(b)
    raw=json.dumps(data,sort_keys=True,separators=(',',':')).encode()
    path.write_bytes(raw)
    assert set(data)=={str(p.relative_to(folder)) for p in folder.rglob('*') if p!=path and p.is_file()}
    for k,v in data.items():assert sha((folder/k).read_bytes())==v
    return dict(files=len(data),manifest=sha(raw),basis=note['manifest'],model=note['model'],
                payload=sum((folder/k).stat().st_size for k in data))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(stage(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
