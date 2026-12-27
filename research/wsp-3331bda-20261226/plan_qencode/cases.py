"""Reconstruct the frozen 1% policy tree from the public archive and intrinsic law."""
from pathlib import Path
import sys,os,json
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
from hashlib import sha256
from collections import Counter
from fractions import Fraction as F
HERE=Path(__file__).resolve().parent
UP=HERE.parent/'e6_dominance'
sys.path.insert(0,str(UP))
import scene as sc
import native as na
from scene import BASE,BASE_WORDS,CTX,inputs,np

PIN='cabf165a64adc32495292e4c52ce39407950dd830d9c66e6f8896d2b6737735d'
PLANS='7627e3f0df3dc250f7fc1e906c8cda2111b8778568a9778e614177efe53bc07a'
TV='0b75b3f53aa62003da15dd7824153503415e9faf3495ae2926cf2966dcda50e1'


def require(x,msg):
    if not x:
        raise ValueError(msg)


def sha(raw):
    return sha256(raw).hexdigest()


def pack(x):
    return json.dumps(x,allow_nan=False,sort_keys=True,separators=(',',':')).encode()


def source():
    raw=(UP/'frozen.json').read_bytes()
    plans=(UP/'plans.json').read_bytes()
    require(sha(raw)==PIN and sha(plans)==PLANS,'frozen inputs')
    info=json.loads(raw)
    for folder,key in ((UP,'hashes'),(UP.parent,'pins')):
        for filename,pin in info[key].items():
            require(sha((folder/filename).read_bytes())==pin,filename)
    p=sc.read_public(info['test'],info['n'])
    require(info['n']==2048 and sc.E6==info['archive'] and sc.digest(p)==json.loads(plans)['worlds'],'worlds')
    return p


def keys(public):
    nodes=sc.first(public)
    table=sc.integrate(public,nodes,sc.OWN)
    result,audit=sc.plan(nodes,table,Counter())
    return result['tv01'],table,audit,nodes


def bind(worlds,selected):
    h=sha256()
    for i,p in enumerate(worlds):
        h.update(pack([sc.digest(p),selected.get(i,())]))
    require(h.hexdigest()==TV and len(selected)==194,'route identity')


def routes():
    data=source()
    entries=json.loads((HERE/'paths.json').read_bytes())
    chosen={int(i):tuple(tuple(map(tuple,z)) for z in keys) for i,keys in entries}
    bind(data,chosen)
    return data,chosen


if __name__=='__main__':
    data=source()
    chosen={i:stops for i,p in enumerate(data) if (stops:=keys(p)[0])}
    bind(data,chosen)
    file=HERE/'paths.json'
    content=pack(list(chosen.items()))+b'\n'
    if file.exists():
        require(file.read_bytes()==content,'new plan')
    else:
        with file.open('xb') as f:
            f.write(content)
    print(len(chosen),sha(content))
