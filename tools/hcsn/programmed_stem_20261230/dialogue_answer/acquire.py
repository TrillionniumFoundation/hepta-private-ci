"""Acquisition of a fixed public research input. Only aggregate evaluation is published."""
from pathlib import Path
import hashlib,sys,json,os,tempfile
from urllib.request import Request,urlopen
REV='3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376'
BLOB='d95b872480b413d935821fdc3c84f8a8f5f29e73'
SIZE=2805274
URL='https://raw.githubusercontent.com/snap-research/locomo/'+REV+'/data/locomo10.json'
def check(x):
    if not x:raise ValueError('source or profile mismatch')
def digest(data):return hashlib.sha256(data).hexdigest()
def verify(raw):
    check(len(raw)==SIZE and hashlib.sha1(('blob '+str(SIZE)+'\0').encode()+raw).hexdigest()==BLOB)
    return digest(raw)
def get(path):
    if path.exists():return verify(path.read_bytes())
    with urlopen(Request(URL,headers={'Accept-Encoding':'identity'}),timeout=60) as f:
        check(f.status==200 and f.url.startswith('https://'))
        raw=f.read(SIZE+1)
    h=verify(raw)
    with path.open('xb') as g:g.write(raw)
    return h
def load(path):
    check(not path.is_symlink())
    raw=path.read_bytes()
    h=verify(raw)
    j=json.loads(raw)
    check(len(j)==10)
    return j,h
if __name__=='__main__':print(get(Path(sys.argv[1])))
