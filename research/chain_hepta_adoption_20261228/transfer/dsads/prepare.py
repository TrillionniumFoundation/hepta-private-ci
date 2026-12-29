"""Read all declared DSADS torso segments in activity, person and segment order."""
from pathlib import Path
from zipfile import ZipFile
import io,hashlib,json,sys,time
import numpy as np
import re
def need(x,k):
    if not x:raise ValueError(k)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def segments(archive):
    with ZipFile(archive) as z:
        nested=[n for n in z.namelist()if n.lower().endswith('.zip')]
        need(len(nested)<=1,'one archive')
        source=io.BytesIO(z.read(nested[0]))if nested else archive
    pattern=re.compile(r'(?:^|/)a(\d{2})/p([1-8])/s(\d{2})\.txt$')
    with ZipFile(source)as z:
        found={}
        for f in z.infolist():
            match=pattern.search(f.filename)
            if not match:continue
            index=tuple(map(int,match.groups()))
            need(index not in found and f.file_size<250000,'segment')
            found[index]=f
        order=[(a,p,s)for a in range(1,20)for p in range(1,9)for s in range(1,61)]
        need(set(found)==set(order),'balanced input')
        x=np.empty((len(order),125,9),dtype='<f4')
        for i,k in enumerate(order):
            signal=np.loadtxt(io.BytesIO(z.read(found[k])),delimiter=',',dtype=np.float64)
            need(signal.shape==(125,45) and np.isfinite(signal).all(),'axes')
            acc=signal[:,:3]
            x[i]=np.column_stack([acc-acc.mean(0),signal[:,3:6],acc])
    labels,people,seq=np.asarray(order,dtype='<i8').T
    return x,labels-1,people,seq
def main(p):
    start=time.perf_counter()
    x,y,g,k=segments(p)
    need(np.isfinite(x).all(),'input')
    with Path('windows.npz').open('xb')as fd:
        np.savez(fd,x=x,y=y,g=g,k=k)
    result=dict(archive=sha(p),bytes=p.stat().st_size,prepared_sha=sha(Path('windows.npz')),
                shape=x.shape,people=np.bincount(g)[1:].tolist(),labels=np.bincount(y).tolist(),
                plan_sha=sha(Path('PLAN_ZH.md')),source_sha=sha(Path(__file__)),seconds=time.perf_counter()-start)
    with Path('PREPARE.json').open('x')as fd:json.dump(result,fd,indent=2,sort_keys=True)
    print(result)
if __name__=='__main__':main(Path(sys.argv[1]))
