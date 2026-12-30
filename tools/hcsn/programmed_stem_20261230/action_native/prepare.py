"""Download fixed compiler sources to an empty, dedicated location. No imports or installation."""
import json,sys,hashlib
from pathlib import Path
from urllib.request import Request,urlopen
ROOT=Path(__file__).resolve().parent
def verify(body,sha):
    actual=hashlib.sha1(('blob '+str(len(body))+'\0').encode()+body).hexdigest()
    if actual!=sha:raise ValueError('wrong Git blob')
def get(dest,local=False):
    spec=json.loads((ROOT/'DEPENDENCIES.json').read_bytes())
    if spec['repository']!='TrillionniumFoundation/Hepta' or spec['commit']!='632c7a928a762b2de842fed56f4d658ad07ff675':raise ValueError('unexpected release')
    if not local:dest.mkdir(exist_ok=False)
    if dest.is_symlink():raise ValueError('unsafe path')
    base='https://raw.githubusercontent.com/'+spec['repository']+'/'+spec['commit']+'/'
    for row in spec['files']:
        name=Path(row['deployed'])
        if name.is_absolute() or '..' in name.parts or name.parts[0]!='hepta':raise ValueError('path')
        p=dest/name
        if not local:
            p.parent.mkdir(exist_ok=True,parents=True)
            with urlopen(Request(base+row['path'],headers={'Accept-Encoding':'identity'}),timeout=90) as f:
                if f.status!=200 or not f.url.startswith('https://'):raise OSError('bad response')
                body=f.read(2<<20)
            verify(body,row['git_blob'])
            with p.open('xb') as g:g.write(body)
        if p.is_symlink():raise ValueError('unexpected link')
        verify(p.read_bytes(),row['git_blob'])
    print(len(spec['files']))
if __name__=='__main__':get(Path(sys.argv[1]),sys.argv[2:]==['--existing'])
