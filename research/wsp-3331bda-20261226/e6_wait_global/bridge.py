"""Only the frozen public TRAIN verifier and the sibling audit code."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'e6_circuit_transfer'))
from native import *
from bounds import bitkey,number,replace_bias


def save_local(filename,data):
    buf=pack(data)
    p=ROOT/filename
    assert p.name==filename and len(buf)<90000
    if p.is_file():assert p.read_bytes()==buf
    else:
        with p.open('xb')as handle:handle.write(buf)
    print(p.name,len(buf),digest(buf)[:16],flush=True)


def shapes(f,w):
    import inspect
    g,o,a=w.entries['0000']
    counts=Counter(len(t['states'])for _,t,_ in w.entries.values())
    print('sizes',min(counts),max(counts),sum(n*m for n,m in counts.items()))
    print('graph type',type(g),list(g)if isinstance(g,dict)and len(g)<12 else '',
           len(g)if hasattr(g,'__len__')else None)
    print('signatures',inspect.signature(w.argmax),inspect.signature(w.legal))
    print('metrics',list(f.verify.metrics(dict(w.orig))))
    pair=next(iter(w.orig))
    print('pair',[type(z).__name__ for z in pair])
    print('mask type',type(o['masks'][0]),len(o['masks'][0]))
    for v in (f.verify.forward,f.verify.metrics):
        try:print(inspect.getsource(v))
        except OSError:pass


if __name__=='__main__':shapes(*open_train())
