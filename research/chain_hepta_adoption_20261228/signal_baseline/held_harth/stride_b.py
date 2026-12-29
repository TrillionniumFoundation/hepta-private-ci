"""Fixed 72/18/10 dispatch comparison on the two earlier UCI sources."""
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
    result={'origin':origin,'x':h(x.tobytes()),'y':h(y.tobytes()),'g':h(g.tobytes()),'k':h(k.tobytes()),
            'samples':len(rows),'numpy':np.__version__,'seconds':time.monotonic()-start,'folds':[]}
    result.update(run_study(x,y,g,4))
    return result


def one(archive):
    start=time.monotonic()
    original=h(archive)
    if original!='16ad0ce709f3f00df18f348610d15bce0884b79e2143f57f446493673f02b8e0':
        raise ValueError('archive')
    with zipfile.ZipFile(io.BytesIO(archive))as z:
        inner=[f for f in z.namelist() if f.lower().endswith('.zip')]
        if len(inner)==1:
            archive=z.read(inner[0])
    ids=[]
    values=[]
    with zipfile.ZipFile(io.BytesIO(archive))as z:
        names=z.namelist()
        for person in range(1,11):
            name,=[n for n in names if n.lower().split('/')[-1]==f'mhealth_subject{person}.log']
            # Only six motion channels and the activity code.
            previous=None
            chunk=[]
            for i,line in enumerate(z.open(name)):
                fields=line.split()
                label=int(float(fields[23]))
                if label!=previous:
                    chunk=[]
                previous=label
                if not label:
                    continue
                chunk.append([float(v)for v in fields[5:11]])
                if len(chunk)==125:
                    x=np.asarray(chunk,dtype=np.float64)
                    values.append(np.concatenate((x[:,:3]-np.mean(x[:,:3],0),x[:,3:],x[:,:3]),1))
                    ids.append((label-1,person,i-124))
                    chunk=[]
    y,g,k=np.asarray(ids,dtype='<i8').T
    x=np.asarray(values,dtype='<f4')
    if not (x.shape==(2681,125,9) and np.isfinite(x).all()):
        raise ValueError('shape')
    result={'origin':original,'x':h(x.tobytes()),'y':h(y.tobytes()),'g':h(g.tobytes()),'k':h(k.tobytes()),
            'samples':len(ids),'numpy':np.__version__,'seconds':time.monotonic()-start,'folds':[]}
    result.update(run_study(x,y,g,5))
    return result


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

def phase_trial(train_x,train_y,live,target,subject,labels,reverse):
    models={};full={}
    for k in 'FQ':
        w,b=affine(fit(design(train_x,k),train_y,k,len(labels)))
        models[k]=(w,b)
    def score(rows,key):
        w,b=models[key]
        x=design(rows,key)@w+b
        need(np.isfinite(x).all(),'score')
        return x.argmax(1).astype('<i8')
    for k in 'FQ':full[k]=score(live,k)
    n=len(live)
    # Allocate the gathering buffer explicitly. Charge all copies to the route.
    def sparse(rows):
        chunk,tail=divmod(len(rows),12)
        kept=chunk*11+max(tail-1,0)
        regular=np.empty((kept,125,9),dtype=rows.dtype)
        regular[:chunk*11].reshape(chunk,11,125,9)[:]=rows[:chunk*12].reshape(chunk,12,125,9)[:,1:]
        if tail>1:regular[chunk*11:]=rows[chunk*12+1:]
        normal=score(regular,'F')
        result=np.empty(len(rows),dtype='<i8')
        result[::12]=score(rows[::12],'Q')
        result[:chunk*12].reshape(chunk,12)[:,1:]=normal[:chunk*11].reshape(chunk,11)
        if tail>1:result[chunk*12+1:]=normal[chunk*11:]
        return result
    want=full['F'].copy()
    want[::12]=full['Q'][::12]
    timers={k:[]for k in 'FT'}
    orders=['FT','TF','TF','FT']*3
    for order in ['FT']+([s[::-1]for s in orders] if reverse else orders):
        for k in order:
            start=time.perf_counter_ns()
            y=score(live,'F')if k=='F'else sparse(live)
            timers[k].append(time.perf_counter_ns()-start)
            need(np.array_equal(y,full[k]if k=='F'else want),'identity')
    mask=(full['F']==target).astype(int)+2*(full['Q']==target).astype(int)
    phase=np.arange(n)%12
    def rows(axis,tags):
        out=[]
        for i,label in tags:
            ok=axis==i
            gain=[int(np.sum(phase[ok & (mask==2)]==j))for j in range(12)]
            loss=[int(np.sum(phase[ok & (mask==1)]==j))for j in range(12)]
            out.append([int(label),int(ok.sum()),int(np.sum(mask[ok]&1)),gain,loss])
        return out
    return dict(n=n,input=h(live.tobytes()),pred={k:h(x.tobytes())for k,x in dict(full,T=want).items()},
        times=timers,people=rows(subject,[(i,i)for i in np.unique(subject)]),classes=rows(target,enumerate(labels)),
        paths=[int(np.sum(phase==j))for j in range(12)])

def run_study(x,y,g,folds):
    out=[]
    classes=19 if folds==4 else 12
    for fold in range(folds):
        test=(g-1)//2==fold
        trainmask=~test&((g-1)//2!=(fold+1)%folds)
        a=x[trainmask].astype('float64')
        u=a.mean((0,1));s=a.std((0,1))
        z=(np.clip((x.astype('float64')-u)/s,-5,5)/5).astype('<f4')
        live=z[test];target=y[test];subject=g[test]
        out.append(phase_trial(z[trainmask],y[trainmask],live,target,subject,range(1,classes+1),bool(fold%2)))
    return dict(results=out)

def main():
    out={}
    for task,url,cap,fn in [
        ('sports','https://archive.ics.uci.edu/ml/machine-learning-databases/00256/data.zip',170800010,reconstruct),
        ('motion','https://archive.ics.uci.edu/static/public/319/mhealth+dataset.zip',75567984,one)]:
        try:
            with urllib.request.urlopen(url,timeout=90)as response:data=response.read(cap+1)
            need(len(data)<=cap,'archive')
            out[task]=fn(data)
        except Exception as e:
            out[task]=dict(error=type(e).__name__,line=traceback.extract_tb(e.__traceback__)[-1].lineno,http=getattr(e,'code',None))
    with open('stride_b.b64','wb')as f:
        f.write(base64.b64encode(zlib.compress(json.dumps(out,sort_keys=True,separators=(',',':')).encode(),9)))
if __name__=='__main__':main()
