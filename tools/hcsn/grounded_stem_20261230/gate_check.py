"""Check the physical values separately from bitwise agreement of the floating ACT responses."""
import sys,json,hashlib
from pathlib import Path
from copy import copy
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from timed_cell import model,h,roles,f,read,need,bits,SOURCE

def check(path,other):
    x=model.bind(path,verify=False)
    parent=h.frozen('timed_cell.json')
    y=copy(x)
    y.w={}
    file=np.memmap(other,mode='r',dtype='<f4')
    need(hashlib.sha256(file).hexdigest()==parent['output'],'timed pin')
    off=0
    for row in x.prog.specs:
        n=int(np.prod(row.shape))
        y.w[row.name]=file[off:off+n].reshape(row.shape)
        off+=n
    need(y.digest()==parent['output'] and len(file)==off,'typed')
    u,ra=roles(x)
    v,rb=roles(y,u)
    need(not any(s[k] for s in [ra,rb] for k in ('wrong','refused','changed')),'actions')
    ref=h.frozen('meta_physical.json')['act']
    digits=np.asarray(h.frozen('star_isolated.json')['manifest']['digits']).reshape(608,2)
    old,_,p=h.read(x)
    new,_,q=h.read(y)
    need(bits(p,q)==0 and np.array_equal(old,new),'latent')
    for bank in [x,y]:
        need(np.array_equal(f.read(bank)[0],digits),'digits')
    w,err=read(y)
    need(hashlib.sha256(w).hexdigest()==parent['timer']['weights'],'clock')
    SOURCE.check()
    return dict(numpy=np.__version__,act=[ra,rb],raw=[x.actions()==ref,y.actions()==ref],
        states=p.size,drift=bits(p,q),timer_error=err,verified=[x.digest(),y.digest()])
if __name__=='__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True))
