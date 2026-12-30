"""Freeze a local distribution of the old and edited organs. No changes to the original packages."""
from pathlib import Path
from hashlib import sha256
import sys,json
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(E/'fact_port'),str(D)]
from pack_port import closure
from update import EXTRA,NEW
def sha(data):return sha256(data).hexdigest()
SRC={'__init__.py':'b0afe930a981e6c0010a31fd579f092f946e234b8973422f019a9303c2568d9e',
     'receiver.py':'559f70a710e0a6d99ccc2698b6c9eba0716c0fa8e2ae3a577757316d21d1a5db',
     'HEAD.json':'ada201b869247e7643d586c0bd0d144def4c34f958df8e035a0a6f419840d0e8',
     'alphabet.py':'494fec19922d1eebf93e85263031bebf9b6c07b4a69d38cad5bed05035429708'}
def patched(file,b):
    if file=='HEAD.json':return (D/'CHILD.json').read_bytes()
    if file=='__init__.py':return b
    s=b.decode()
    if file=='alphabet.py':
        s=s.replace('LABEL = {','ADDRESS.update('+repr(EXTRA)+')\nLABEL = {')
        s=s.replace('len(text) <= 32','len(text) <= 40')
        return (s+'\nGLYPHS.update('+repr(NEW)+')\n').encode()
    assert file=='receiver.py'
    for a,b,n in [('<= 3456','<= 4320',1),('<= 11520','<= 14400',1),('<= 184364','<= 230444',1),
                  ('n <= 32','n <= 40',2),('<= 5000','<= 6000',1)]:
        assert s.count(a)==n
        s=s.replace(a,b)
    return s.encode()
def export(folder,deps,model):
    files=closure(deps,model)
    for name,expected in SRC.items():
        b=(E/'modal_spelling'/name).read_bytes()
        assert sha(b)==expected
        files['engine/modal_spelling/'+name]=b
        files['engine/modal_child/'+name]=patched(name,b)
    files['engine/modal_family/speak.py']=(D/'speak.py').read_bytes()
    d={k:sha(v) for k,v in sorted(files.items())}
    raw=json.dumps(d,sort_keys=True,separators=(',',':')).encode()
    folder.mkdir()
    for k,b in files.items():
        assert not Path(k).is_absolute() and '..' not in Path(k).parts
        target=folder/k
        target.parent.mkdir(exist_ok=True,parents=True)
        with target.open('xb') as f:f.write(b)
    (folder/'manifest.json').write_bytes(raw)
    return dict(items=len(files),manifest=sha(raw),model=d['model.json'],payload=sum(map(len,files.values())))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(export(*map(Path,sys.argv[1:])),sort_keys=True))
