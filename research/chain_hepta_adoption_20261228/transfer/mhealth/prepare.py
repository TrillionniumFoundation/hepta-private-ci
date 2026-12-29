"""Read only the six ankle motion channels and activity codes."""
from pathlib import Path
import io,json,sys,zipfile,hashlib,re
import numpy as np

def need(x,k):
    if not x:raise ValueError(k)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def prepare(p):
    with zipfile.ZipFile(p)as z:
        nested=[n for n in z.namelist()if n.lower().endswith('.zip')]
        need(len(nested)<=1,'one dataset')
        data=io.BytesIO(z.read(nested[0]))if nested else p
    logs={}
    with zipfile.ZipFile(data)as z:
        for info in z.infolist():
            m=re.search(r'(?:^|/)mhealth_subject(\d+)\.log$',info.filename,re.I)
            if m:
                n=int(m[1])
                need(n not in logs and info.file_size < 80000000,'motion file')
                logs[n]=info
        need(sorted(logs)==list(range(1,11)),'all ten volunteers')
        X=[];Y=[];G=[];K=[];counts=[]
        for n in range(1,11):
            a=np.loadtxt(io.BytesIO(z.read(logs[n])),dtype=np.float64,usecols=(5,6,7,8,9,10,23))
            need(a.shape[1]==7 and np.isfinite(a).all(),'six motion channels and class')
            y=a[:,6].astype(np.int64)
            need(np.array_equal(y,a[:,6]) and y.min()>=0 and y.max()<=12,'activity')
            raw=np.bincount(y,minlength=13)
            kept=np.zeros(13,dtype=np.int64)
            breaks=np.r_[0,np.where(y[1:]!=y[:-1])[0]+1,len(y)]
            for i,j in zip(breaks[:-1],breaks[1:]):
                cls=y[i]
                if cls==0:continue
                for start in range(i,j-124,125):
                    block=a[start:start+125,:6]
                    acc=block[:,:3]
                    X.append(np.column_stack((acc-acc.mean(0),block[:,3:],acc)))
                    Y.append(cls-1);G.append(n);K.append(start)
                    kept[cls]+=1
            counts.append(dict(subject=n,rows=raw.tolist(),windows=kept.tolist(),unused=(raw-kept*125).tolist()))
    x=np.array(X,dtype='<f4')
    y,g,k=[np.array(v,dtype='<i8')for v in (Y,G,K)]
    need(x.shape==(len(y),125,9)and np.isfinite(x).all(),'representation')
    for n in range(1,11):
        need(np.all(np.diff(k[g==n])>=125),'nonoverlap')
    for i in range(5):
        test=(g-1)//2==i
        val=(g-1)//2==(i+1)%5
        need(set(y[~(test|val)])==set(range(12)),'train classes')
    with Path('windows.npz').open('xb')as f:np.savez(f,x=x,y=y,g=g,k=k)
    info=dict(archive=sha(p),bytes=p.stat().st_size,prepared_sha=sha(Path('windows.npz')),
        plan_sha=sha(Path('PLAN_ZH.md')),source_sha=sha(Path(__file__)),shape=x.shape,counts=counts,
        labels=np.bincount(y,minlength=12).tolist(),people=np.bincount(g)[1:].tolist())
    with Path('PREPARE.json').open('x')as f:json.dump(info,f,indent=1,sort_keys=True)
    print(info['archive'],info['shape'],info['people'],info['labels'])
if __name__=='__main__':prepare(Path(sys.argv[1]))

