"""Read only the pinned, hashed regular files in the public execution archive, without extracting it."""
import json,io,tarfile,re,hashlib
from pathlib import Path,PurePosixPath
ROOT=Path(__file__).resolve().parent
PACKAGE='d18552fd10126575faff0d91c9272429427a03f26ebc40f5515d7eed2b454c67'
INDEX='78b0ae4f91888684cffa73f2d2544678bd02ed59fc8fa7322aae5fbe1e438370'
BASE='execution/downloads/hf/weights/instances/ncc5c260f/'
SCAN='execution/downloads/scan/'
PREFIX='WeightCode-297c24db4b63c09a78d3552ac5f90865eaf95c9a/weightcode/'
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(path):
    p=PurePosixPath(path)
    if p.is_absolute() or '..' in p.parts or str(p)!=path:raise ValueError('bad path')
    return path

class Files:
    def __init__(self,archive,index=None):
        data=Path(archive).read_bytes()
        if sha(data)!=PACKAGE:raise ValueError('execution archive identity')
        with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as f:
            items=list(f)
            assert len(items)==122 and sum(m.size for m in items)==21088252
            assert len({safe(m.name) for m in items if m.isfile()})==len(items)
            manifest=f.extractfile('ARTIFACTS.json').read()
            assert sha(manifest)==INDEX
            if index is not None:assert Path(index).read_bytes()==manifest
            rows=json.loads(manifest)['files']
            self.index={safe(r['path']):r for r in rows}
            assert len(self.index)==len(rows)
            self.data={}
            for r in rows:
                key=r['sha256']
                assert re.fullmatch('[0-9a-f]{64}',key)
                if key not in self.data:
                    b=f.extractfile('cas/'+key).read()
                    assert sha(b)==key
                    self.data[key]=b
                assert len(self.data[key])==r['bytes']
    def get(self,name):
        return self.data[self.index[safe(name)]['sha256']]
    def source(self,suffix):
        key=PREFIX+safe(suffix)
        with tarfile.open(fileobj=io.BytesIO(self.get('source.tar.gz')),mode='r:gz') as f:
            a=[m for m in f if m.name==key]
            assert len(a)==1 and a[0].isfile() and a[0].size<200000
            return f.extractfile(a[0]).read().decode()
