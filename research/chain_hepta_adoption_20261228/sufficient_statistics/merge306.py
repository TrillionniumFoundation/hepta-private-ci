"""Public DSADS, two logical exchanges for the existing F readout."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import itertools,struct,io,hashlib,json,re,sys,zipfile,time,urllib.request,statistics,traceback,zlib,base64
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

# Pack the sufficient statistics used by the two exchanges.
def wire(n,*arr):
    return struct.pack('<Q',n)+b''.join(np.asarray(x,dtype='<f8').tobytes() for x in arr)

def raw_packet(x):
    t=x.astype('float64').reshape(-1,9)
    mean=t.mean(0)
    return wire(len(t),mean,((t-mean)**2).sum(0))

def parse_raw(packet):
    need(len(packet)==152,'raw size')
    n=struct.unpack('<Q',packet[:8])[0]
    t=np.frombuffer(packet[8:],dtype='<f8')
    return n,t[:9],t[9:]

def merge_raw(a,b):
    n,u,s=a
    m,v,t=b
    d=v-u
    return n+m,u+(m/(m+n))*d,s+t+(m*n/(m+n))*d*d

def normalize(x,header):
    u,s=np.frombuffer(header,dtype='<f8').reshape(2,9)
    return (np.clip((x.astype('float64')-u)/s,-5,5)/5).astype('<f4')

def norm_bytes(stat):
    n,u,s=stat
    return np.array([u,np.sqrt(s/n)],dtype='<f8').tobytes()

def feature_packet(f,y):
    t=np.eye(19)[y]
    u=f.mean(0);v=t.mean(0)
    gram=(f-u).T@(f-u)
    cross=(f-u).T@(t-v)
    return wire(len(f),u,v,gram[np.triu_indices(144)],cross)

def parse_feature(packet):
    need(len(packet)==106720,'feature size')
    n=struct.unpack('<Q',packet[:8])[0]
    t=np.frombuffer(packet[8:],dtype='<f8')
    gram=np.empty((144,144))
    i,j=np.triu_indices(144)
    gram[i,j]=gram[j,i]=t[163:10603]
    return n,t[:144],t[144:163],gram,t[10603:].reshape(144,19)

def merge_feature(a,b):
    n,u,v,g,c=a
    m,w,z,h,d=b
    l=w-u;r=z-v
    f=m/(n+m)
    return n+m,u+f*l,v+f*r,g+h+(m*n/(m+n))*np.outer(l,l),c+d+(m*n/(m+n))*np.outer(l,r)

def combine(v,op):
    out=v[0]
    for x in v[1:]:out=op(out,x)
    return out

def solve(stat):
    n,u,v,g,c=stat
    scale=np.sqrt(np.maximum(0,np.diag(g))/n)
    scale[scale<1e-6]=1
    a=g/np.outer(scale,scale)+n*.01*np.eye(144)
    rhs=c/scale[:,None]
    z=np.linalg.solve(a,rhs)
    w,b=affine((u,scale,z,v))
    return w,b,float(abs(a@z-rhs).max())

def assess(score,ref,y):
    pred=score.argmax(1).astype('<i8')
    old=ref.argmax(1)
    gap=np.diff(np.partition(ref,-2,axis=1)[:,-2:],axis=1)[:,0]
    diff=np.abs(score-ref).max(1)
    need(np.isfinite(diff).all(),'scores')
    return dict(max_error=float(diff.max()),stable=int((gap>2*diff).sum()),
                changed=int((old!=pred).sum()),hits=int((y==pred).sum()),pred=h(pred.tobytes()))

def panel(x,y,g,fold):
    cuts=(g-1)//2
    train=(cuts!=fold)&(cuts!=(fold+1)%4)
    people=sorted(map(int,np.unique(g[train])))
    test=cuts==fold
    need(len(people)==4 and train.sum()==4560 and test.sum()==2280,'fold')
    def direct(mask,header=None):
        if header is None:
            a=x[mask].astype('float64')
            header=np.array([a.mean((0,1)),a.std((0,1))],dtype='<f8').tobytes()
        tr=design(normalize(x[mask],header),'F')
        ev=design(normalize(x[test],header),'F')
        w,b=affine(fit(tr,y[mask],'F',19))
        return ev@w+b,header,h(w.astype('<f8').tobytes()+b.astype('<f8').tobytes())
    ref,old_header,source=direct(train)
    t=time.monotonic_ns()
    rows=[raw_packet(x[g==p]) for p in people]
    header=norm_bytes(combine(list(map(parse_raw,rows)),merge_raw))
    t1=time.monotonic_ns()
    packets=[feature_packet(design(normalize(x[g==p],header),'F'),y[g==p]) for p in people]
    t2=time.monotonic_ns()
    terms=list(map(parse_feature,packets))
    w,b,error=solve(combine(terms,merge_feature))
    t3=time.monotonic_ns()
    live=design(normalize(x[test],header),'F')
    score=live@w+b
    original=assess(ref,ref,y[test]);main=assess(score,ref,y[test])
    orders=[]
    for z in itertools.permutations(range(4)):
        ww,bb,r=solve(combine([terms[i] for i in z],merge_feature))
        v=assess(live@ww+bb,ref,y[test])
        orders.append([v['changed'],v['max_error'],v['stable'],r])
    drops=[]
    for i,p in enumerate(people):
        mask=train&(g!=p)
        fixed,_,_=direct(mask,header)
        refit,_,_=direct(mask)
        wm,bm,_=solve(combine([terms[j]for j in range(4)if j!=i],merge_feature))
        use=live@wm+bm
        drops.append(dict(excluded=p,fixed=assess(use,fixed,y[test]),fresh=assess(use,refit,y[test]),
                        refit_hits=int((refit.argmax(1)==y[test]).sum())))
    return dict(fold=fold,people=people,reference=original,baseline=source,primary=main,orders=orders,
        drop=drops,header_change=float(abs(np.frombuffer(header,'<f8')-np.frombuffer(old_header,'<f8')).max()),
        headers=[h(q) for q in rows],statistics=[h(q) for q in packets],broadcast=h(header),
        body=[sum(map(len,rows)),len(header)*4,sum(map(len,packets))],
        raw=[x[train].nbytes,y[train].nbytes],ns=[t1-t,t2-t1,t3-t2],normal_residual=error)

def export(data):
    x,y,g,k=reconstruct(data)
    return dict(stage='complete',numpy=np.__version__,origin=h(data),input=h(x.tobytes()),
                panels=[panel(x,y,g,i) for i in range(4)])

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
    with open('merge306.b64','wb') as f:f.write(payload)
if __name__=='__main__':main()
