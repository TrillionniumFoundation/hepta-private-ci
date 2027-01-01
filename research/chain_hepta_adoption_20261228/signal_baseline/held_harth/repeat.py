"""Frozen class-weighting comparison on the two earlier UCI sources."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
import io,hashlib,json,re,sys,zipfile,time,urllib.request,statistics,traceback,zlib,base64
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


def descriptors(z):
    a=z.astype(np.float64)
    # Include within-triad magnitude after the historical normalization.
    a=np.concatenate(
        (a,np.sqrt((a.reshape(len(a),125,3,3)**2).sum(-1))),axis=2)
    u=a.mean(1)
    b=a-u[:,None,:]
    rms=np.sqrt((b*b).mean(1))
    delta=np.diff(a,axis=1)
    cols=[u,np.log(rms+1e-4),np.log(np.sqrt((delta*delta).mean(1))+1e-4)]
    p=np.abs(np.fft.rfft(b,axis=1))**2
    for lo,hi in ((1,2),(2,4),(4,8),(8,16),(16,32),(32,63)):
        cols.append(np.log(np.sqrt(2*p[:,lo:hi].sum(1))/125+1e-4))
    r=b/np.maximum(1e-4,rms[:,None,:])
    for k in (1,4,8,16,32):
        cols.append((r[:,k:]*r[:,:-k]).mean(1))
    i,j=np.triu_indices(a.shape[-1],1)
    cols.append((r.transpose(0,2,1)@r/125)[:,i,j])
    f=np.column_stack(cols)
    if f.shape!=(len(a),234)or not np.isfinite(f).all():raise ValueError('signal')
    return f

def kernel(x,p):
    xx=(x*x).sum(1)
    pp=(p*p).sum(1)
    d=np.maximum(0.,xx[:,None]+pp[None,:]-2*(x@p.T))/x.shape[1]
    return .5*(np.exp(-d)+np.exp(-4*d))

def features_fit(x,y,g,classes):
    u=x.mean(0)
    s=np.maximum(x.std(0),1e-6)
    x=np.clip((x-u)/s,-4,4)
    points=[]
    for person in np.unique(g):
        for label in range(classes):
            values=x[(g==person)&(y==label)]
            if not len(values):continue
            for block in np.array_split(values,min(len(values),6)):
                points.append(block.mean(0))
    p=np.asarray(points)
    k=kernel(x,p)
    c=k.mean(0)
    r=np.maximum(k.std(0),1e-6)
    a=(k-c)/r
    t=np.eye(classes)[y]
    prior=t.mean(0)
    w=np.linalg.solve(a.T@a+len(x)*.01*np.eye(len(p)),a.T@(t-prior))
    # Fold the standardization into the exported matrix and intercept.
    weight=w/r[:,None]
    return u,s,p,weight,prior-c@weight

def scores(x,model):
    u,s,p,w,b=model
    return kernel(np.clip((x-u)/s,-4,4),p)@w+b

def features(x):
    """Only within-window transformations, with fixed component order."""
    a=x.astype(np.float64)
    u=a.mean(1)
    centered=a-u[:,None,:]
    cols=[u,a.std(1)]
    moment=np.column_stack(cols)
    cols.extend([a.min(1),a.max(1),np.sqrt(np.mean(np.diff(a,axis=1)**2,1)),
                 np.mean(centered[:,1:]*centered[:,:-1],1)])
    coef=np.fft.rfft(centered,axis=1)
    power=np.abs(coef)**2
    for lo,hi in [(1,2),(2,4),(4,8),(8,16),(16,32),(32,63)]:
        cols.append(np.sqrt(2*power[:,lo:hi].sum(1))/125)
    cov=centered.transpose(0,2,1)@centered/125
    i,j=np.triu_indices(9,1)
    cols.append(cov[:,i,j])
    spectrum=np.column_stack(cols)
    if spectrum.shape!=(len(a),144) or not np.isfinite(spectrum).all():
        raise ValueError('design')
    return {'moment':moment,'spectrum':spectrum}



def transform(z,arm):
    return np.vstack([features(t)['spectrum'] if arm in 'SKV' else descriptors(t) for t in np.array_split(z,(len(z)+511)//512)])
def train(z,y,g,arm,classes):
    x=transform(z,arm)
    if arm in 'NK':return features_fit(x,y,g,classes)
    if arm in 'WV':
        w=1./np.sqrt(np.bincount(y,minlength=classes)[y])
        w/=w.sum()
        u=w@x
        sd=np.sqrt(w@((x-u)**2));s=np.where(sd<1e-6,1,sd)
        a=(x-u)/s
        t=np.eye(classes)[y]
        prior=w@t
        A=a.T*w
        beta=np.linalg.solve(A@a+.01*np.eye(a.shape[1]),A@(t-prior))
        return u,s,beta,prior
    u=x.mean(0);sd=x.std(0);s=np.where(sd<1e-6,1,sd)
    x=(x-u)/s
    t=np.eye(classes)[y];p=t.mean(0)
    w=np.linalg.solve(x.T@x+len(x)*.01*np.eye(x.shape[1]),x.T@(t-p))
    return u,s,w,p

def decide(z,arm,model):
    x=transform(z,arm)
    if arm in 'NK':logits=scores(x,model)
    else:
        u,s,w,p=model
        logits=((x-u)/s)@w+p
    need(np.isfinite(logits).all(),'logits')
    return logits.argmax(1).astype('<i8')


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
        decisions={};clocks={};models={}
        for arm in 'SLNVW':
            start=time.monotonic()
            models[arm]=train(z[trainmask],y[trainmask],g[trainmask],arm,classes)
            clocks[arm]=dict(fit=time.monotonic()-start,model_bytes=sum(k.nbytes for k in models[arm]),times=[])
            decide(live[:32],arm,models[arm])
        for r in range(5):
            order=('SLNVW' if fold%2==0 else 'WVNLS')
            for arm in order[r:]+order[:r]:
                start=time.monotonic()
                pred=decide(live,arm,models[arm])
                clocks[arm]['times'].append(time.monotonic()-start)
                if arm in decisions:need(np.array_equal(decisions[arm],pred),'agreement')
                decisions[arm]=pred
        mask=sum((decisions[arm]==target).astype(int)*(1<<i)for i,arm in enumerate('SLNVW'))
        bins=[]
        for person in np.unique(subject):
            for label in range(classes):
                hist=np.bincount(mask[(subject==person)&(target==label)],minlength=32).tolist()
                bins.append([int(person),label+1,*[[j,n]for j,n in enumerate(hist)if n]])
        out.append(dict(id=fold,bins=bins,input=h(live.tobytes()),pred={a:h(p.tobytes())for a,p in decisions.items()},times=clocks))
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
    with open('repeat.b64','wb')as f:
        f.write(base64.b64encode(zlib.compress(json.dumps(out,sort_keys=True,separators=(',',':')).encode(),9)))
if __name__=='__main__':main()
