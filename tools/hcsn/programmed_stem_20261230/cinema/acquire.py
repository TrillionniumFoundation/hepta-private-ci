"""Separate retrieval stages, pin the bytes, do not import benchmark code."""
import sys,json,hashlib,urllib.request,re
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
D=Path(__file__).resolve().parent
PINS=json.loads((D/'PUBLIC.json').read_bytes())
def seal(f,b):
    if f.exists():assert f.read_bytes()==b
    else:
        with f.open('xb') as w:w.write(b)
def check(k,b):
    r=PINS[k]
    assert len(b)==r['size'] and hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==r['oid']
    return b
def raw(folder,k):return check(k,(folder/k).read_bytes())
def pull(folder,k):
    f=folder/k
    r=PINS[k]
    if not f.exists():
        url='https://huggingface.co/datasets/{repo}/resolve/{sha}/{path}'.format(**r)
        with urllib.request.urlopen(url,timeout=90) as req:data=req.read(r['size']+1)
        seal(f,check(k,data))
    data=raw(folder,k)
    print(k,len(data),hashlib.sha256(data).hexdigest(),flush=True)
def run(folder,stage):
    files={'develop':['kb.txt',*[f'{i}_dev.txt' for i in [1,2,3]]],
           'versions':[f'kb_{w}.txt' for w in ('swapped','renamed','deleted')],
           'test':[f'{i}_test.txt' for i in [1,2,3]]+['renamed_eval.txt','deleted_eval.json','swapped_eval.json']}[stage]
    folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as p:list(p.map(lambda k:pull(folder,k),files))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(Path(sys.argv[1]),sys.argv[2])
