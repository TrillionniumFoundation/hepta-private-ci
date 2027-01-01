"""Export the frozen DSADS fold-one F model and an aggregate parity receipt."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import random,io,hashlib,json,re,sys,zipfile,time,urllib.request,statistics,traceback,zlib,base64
import numpy as np

def need(x,k):
    if not x:raise ValueError(k)
def h(data):
    return hashlib.sha256(data).hexdigest()


def reconstruct(archive):
    origin=h(archive)
    if origin!='f42ad7744ecf14151c9fa3a86dfb5b24de9d7cb7ffe956ef5de242983459c77e':
        raise ValueError('archive')
    start=time.monotonic()
    with zipfile.ZipFile(io.BytesIO(archive))as z:
        paths={}
        for item in z.namelist():
            m=re.search(r'(a[0-9]{2}/p[1-8]/s[0-9]{2}\.txt)$',item)
            if m:
                if m[1] in paths:raise ValueError('duplicate')
                paths[m[1]]=item
        if len(paths)!=9120:raise ValueError('segments')
        x=np.empty((9120,125,9),dtype='<f4')
        rows=[]
        for activity in range(1,20):
            for person in range(1,9):
                for segment in range(1,61):
                    key=f'a{activity:02d}/p{person}/s{segment:02d}.txt'
                    block=np.array([[float(v)for v in line.split(b',')[:6]]for line in z.open(paths[key])],dtype=np.float64)
                    if block.shape!=(125,6):raise ValueError('shape')
                    data=x[len(rows)]
                    data[:,:3]=block[:,:3]-block[:,:3].mean(0)
                    data[:,3:6]=block[:,3:]
                    data[:,6:]=block[:,:3]
                    rows.append([activity-1,person,segment])
    y,g,k=np.asarray(rows,dtype='<i8').T
    return x,y,g,k

def compact_view(z,layout):
    a=np.ascontiguousarray(z.transpose(0,2,1),dtype=np.float64)
    n=len(a)
    u=a.mean(2)
    b=a-u[:,:,None]
    cov=b@b.transpose(0,2,1)/125
    rms=np.sqrt(np.diagonal(cov,axis1=1,axis2=2))
    freq=np.fft.rfft(b,axis=2)
    energy=freq.real**2+freq.imag**2
    bands=np.sqrt(2*np.add.reduceat(energy,[1,2,4,8,16,32],axis=2))/125
    block=bands.transpose(0,2,1).reshape(n,54)
    i,j=np.triu_indices(9,1)
    upper=cov[:,i,j]
    if layout=='F':
        delta=np.diff(a,axis=2)
        grad=np.sqrt(np.einsum('ijt,ijt->ij',delta,delta)/124)
        lag=np.einsum('ijt,ijt->ij',b[:,:,1:],b[:,:,:-1])/124
        out=np.column_stack([u,rms,a.min(2),a.max(2),grad,lag,block,upper])
    elif layout=='C':
        out=np.column_stack([u,rms,block,upper])
    else:
        s=np.maximum(rms,1e-4)
        out=np.column_stack([u,np.log(rms+1e-4),np.log(block+1e-4),upper/(s[:,i]*s[:,j])])
    need(out.shape==(n,144 if layout=='F' else 108)and np.isfinite(out).all(),'layout')
    return out

def design(z,key):
    return np.concatenate([compact_view(z[j:j+128],key)for j in range(0,len(z),128)])

def fit(f,y,arm,nclasses):
    target=np.eye(nclasses)[y]
    if arm=='H':
        a=1./np.sqrt(np.bincount(y,minlength=nclasses)[y])
        a/=a.sum()
        mean=a@f
        sd=np.sqrt(a@((f-mean)**2))
        prior=a@target
    else:
        mean=f.mean(0)
        sd=f.std(0)
        prior=target.mean(0)
    s=np.where(sd<1e-6,1,sd)
    z=(f-mean)/s
    if arm=='H':
        t=z.T*a
        w=np.linalg.solve(t@z+.01*np.eye(z.shape[1]),t@(target-prior))
    else:
        w=np.linalg.solve(z.T@z+len(z)*.01*np.eye(z.shape[1]),z.T@(target-prior))
    return mean,s,w,prior

def affine(model):
    mean,sd,w,prior=model
    wt=w/sd[:,None]
    return wt,prior-mean@wt

def export(data):
    x,y,g,k=reconstruct(data)
    group=(g-1)//2
    train=(group==0)|(group==3)
    test=group==1
    need(train.sum()==4560 and test.sum()==2280,'counts')
    a=x[train].astype('float64')
    u=a.mean((0,1));s=a.std((0,1))
    need(np.all(s>0),'scale')
    z=(np.clip((x.astype('float64')-u)/s,-5,5)/5).astype('<f4')
    live=z[test]
    need(h(live.tobytes())=='1f9d57a493f6340403cf60a95a5fe07988423de22e73e502957bde97f4d2770e','input')
    start=time.perf_counter_ns()
    w,b=affine(fit(design(z[train],'F'),y[train],'F',19))
    fit_ns=time.perf_counter_ns()-start
    model=b''.join(np.ascontiguousarray(t,dtype='<f8').tobytes()for t in (u,s,w,b))
    need(len(model)==22184 and np.all(np.isfinite(np.frombuffer(model,dtype='<f8'))),'export')
    feat=design(live,'F')
    scores=feat@w+b
    pred=scores.argmax(1).astype('<i8')
    target=y[test]
    correct=pred==target
    gap=np.diff(np.partition(scores,-2,axis=1)[:,-2:],axis=1)[:,0]
    need(np.isfinite(scores).all() and np.min(gap)>0,'choices')
    anchor=np.array([0,1,2,3,7,15,31,63,127,128,255,256,511,512,1023,1024,2047,2048,2279],dtype=int)
    records={}
    for key,r in dict(x=x,y=y,g=g,k=k,raw=x[test],labels=target,norm=live,
                       decision=pred,model=np.frombuffer(model,'u1')).items():
        records[key]=h(r.tobytes())
    return dict(stage='complete',algorithm='f144-dsads-f1-v1',origin=h(data),rows=len(live),
                trained=int(train.sum()),classes=19,recipe='9-9-144x19-19-f64le',
                sha256=records,weight_sha=h(model[144:]),bytes=len(model),fit_ns=fit_ns,
                numpy=np.__version__,python=sys.version.split()[0],
                hits=int(correct.sum()),by_activity=correct.reshape(19,-1).sum(1).tolist(),
                first_success=int(np.flatnonzero(correct)[0]),gap=float(gap.min()),
                min_gap_index=int(gap.argmin()),anchors=anchor.tolist(),
                anchor_scores=base64.b64encode(scores[anchor].astype('<f8').tobytes()).decode(),
                data=base64.b64encode(model).decode())

def main():
    try:
        with urllib.request.urlopen('https://archive.ics.uci.edu/ml/machine-learning-databases/00256/data.zip',timeout=90) as response:
            data=response.read(170800011)
        need(len(data)<=170800010,'size')
        result=export(data)
    except Exception as e:
        result=dict(stage='incomplete',error=type(e).__name__,line=traceback.extract_tb(e.__traceback__)[-1].lineno,
                    http=getattr(e,'code',None))
    payload=base64.b64encode(zlib.compress(json.dumps(result,sort_keys=True,separators=(',',':')).encode(),9))
    need(len(payload)<=65536,'bound')
    with open('export293.b64','wb') as f:f.write(payload)
if __name__=='__main__':main()
