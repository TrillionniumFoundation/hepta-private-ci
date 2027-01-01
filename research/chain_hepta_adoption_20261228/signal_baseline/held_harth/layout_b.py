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
    u,s,w,p=model
    logits=((x-u)/s)@w+p
    need(np.isfinite(logits).all(),'logits')
    return logits.argmax(1).astype('<i8')


def vectorize(rows,arm):
    # The feature order is exactly that of the reference readout.
    if arm=='W':
        base=np.ascontiguousarray(rows.transpose(0,2,1),dtype=np.float64)
        extra=np.sqrt((base.reshape(len(rows),3,3,125)**2).sum(2))
        a=np.concatenate((base,extra),axis=1)
    else:
        a=np.ascontiguousarray(rows.transpose(0,2,1),dtype=np.float64)
    mean=a.mean(2)
    centered=a-mean[:,:,None]
    cov=centered@centered.transpose(0,2,1)/125
    rms=np.sqrt(np.diagonal(cov,axis1=1,axis2=2))
    diff=np.diff(a,axis=2)
    gradient=np.sqrt(np.einsum('ijt,ijt->ij',diff,diff)/124)
    spec=np.fft.rfft(centered,axis=2)
    power=spec.real**2+spec.imag**2
    bands=np.sqrt(2*np.add.reduceat(power,[1,2,4,8,16,32],axis=2))/125
    flat=bands.transpose(0,2,1).reshape(len(a),-1)
    i,j=np.triu_indices(a.shape[1],1)
    if arm=='W':
        cols=[mean,np.log(rms+1e-4),np.log(gradient+1e-4),np.log(flat+1e-4)]
        r=centered/np.maximum(1e-4,rms[:,:,None])
        for k in (1,4,8,16,32):
            cols.append(np.einsum('ijt,ijt->ij',r[:,:,k:],r[:,:,:-k])/(125-k))
        cols.append((r@r.transpose(0,2,1)/125)[:,i,j])
    else:
        lag=np.einsum('ijt,ijt->ij',centered[:,:,1:],centered[:,:,:-1])/124
        cols=[mean,rms,a.min(2),a.max(2),gradient,lag,flat,cov[:,i,j]]
    out=np.column_stack(cols)
    need(out.shape==(len(rows),234 if arm=='W' else 144)and np.isfinite(out).all(),'design')
    return out

def optimized(rows,arm):
    return np.concatenate([vectorize(rows[l:l+128],arm)for l in range(0,len(rows),128)])

def measure(live,models,reference,seed,reverse):
    def score(x,k):
        u,s,b,p=models[k]
        z=((x-u)/s)@b+p
        need(np.isfinite(z).all(),'finite')
        return z
    def submit(key):
        if key=='S':return decide(live,'S',models['S'])
        if key=='F':return score(optimized(live,'S'),'S').argmax(1).astype('<i8')
        rng=random.Random(seed)
        toss=np.fromiter((rng.randrange(100)for _ in live),dtype=np.uint8,count=len(live))
        path=np.where(toss<72,0,np.where(toss<90,1,2)).astype(np.uint8)
        out=np.empty(len(live),dtype='<i8')
        for i,k in enumerate('SVW'):
            slots=np.flatnonzero(path==i)
            if not len(slots):continue
            if key=='D':out[slots]=decide(live[slots],k,models[k])
            else:out[slots]=score(optimized(live[slots],k),k).argmax(1)
        return out
    rng=random.Random(seed)
    path=np.array([0 if v<72 else (1 if v<90 else 2)for v in (rng.randrange(100)for _ in live)],dtype=np.uint8)
    wanted=reference[path,np.arange(len(path))]
    numerical={}
    for i,k in enumerate('SVW'):
        ref=transform(live,k)
        alt=optimized(live,k)
        a=score(ref,k)
        b=score(alt,k)
        best=np.partition(a,-2,axis=1)[:,-2:]
        margin=best[:,1]-best[:,0]
        errors=np.abs(a-b).max(1)
        numerical[k]=dict(max_score=float(errors.max()),max_feature=float(np.abs(alt-ref).max()),
            min_margin=float(margin.min()),same=int((a.argmax(1)==b.argmax(1)).sum()),
            certified=int((margin>2*errors).sum()),new=h(b.argmax(1).astype('<i8').tobytes()))
    orders=['SDRF','DFSR','FRDS','RSFD']
    # Each treatment occupies each ordinal position once.
    orders=orders+[s[::-1]for s in orders]
    times={k:[]for k in 'SDFR'}
    hits={k:[]for k in times}
    for order in ['SDFR']+(orders[::-1]if reverse else orders):
        for key in order:
            start=time.perf_counter_ns()
            y=submit(key)
            times[key].append(time.perf_counter_ns()-start)
            hits[key].append(int((y==(reference[0]if key in 'SF'else wanted)).sum()))
    return dict(n=len(live),input=h(live.tobytes()),pred={k:h(x.tobytes())for k,x in zip('SVWX',[*reference,wanted])},
        draws=h(path.tobytes()),times=times,same=hits,bounds=numerical)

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
        models={arm:train(z[trainmask],y[trainmask],g[trainmask],arm,classes)for arm in 'SVW'}
        all_pred=np.stack([decide(live,arm,models[arm])for arm in 'SVW'])
        out.append(measure(live,models,all_pred,202612290270+folds*100+fold,bool(fold%2)))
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
    with open('layout_b.b64','wb')as f:
        f.write(base64.b64encode(zlib.compress(json.dumps(out,sort_keys=True,separators=(',',':')).encode(),9)))
if __name__=='__main__':main()
