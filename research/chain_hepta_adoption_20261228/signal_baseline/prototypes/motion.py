"""Independent public UCI MHEALTH window identities. No model or participant rows are exported."""
import hashlib, io, json, re, tempfile, time, urllib.request, zipfile
import numpy as np

def h(data):
    return hashlib.sha256(data).hexdigest()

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

def run_study(x,y,g,folds):
    results=[]
    classes=19 if folds==4 else 12
    for i in range(folds):
        test=(g-1)//2==i
        valid=(g-1)//2==(i+1)%folds
        fit=~(test|valid)
        a=x[fit].astype('float64')
        u=a.mean((0,1));s=a.std((0,1))
        z=(np.clip((x.astype('float64')-u)/s,-5,5)/5).astype('<f4')
        start=time.monotonic()
        model=features_fit(descriptors(z[fit]),y[fit],g[fit],classes)
        train_seconds=time.monotonic()-start
        v=scores(descriptors(z[valid]),model).argmax(1)
        live=z[test]
        start=time.monotonic()
        logits=scores(descriptors(live),model)
        preds=logits.argmax(1).astype('<i8')
        elapsed=time.monotonic()-start
        if not np.isfinite(logits).all():raise ValueError('nonfinite')
        q=np.sort(logits,axis=1)
        ok=preds==y[test]
        rows=[[int(person),label+1,int(ok[t].sum()),int(t.sum())]
            for person in np.unique(g[test])for label in range(classes)
            for t in [(g[test]==person)&(y[test]==label)]]
        results.append(dict(fold=i,tally=rows,train=list(map(int,np.unique(g[fit]))),
            validation_hits=int((v==y[valid]).sum()),test_hits=int(ok.sum()),
            input=h(live.tobytes()),output=h(preds.tobytes()),n=len(live),
            model=[list(v.shape)for v in model],bytes=sum(v.nbytes for v in model),
            margin=float((q[:,-1]-q[:,-2]).min()),fit_seconds=train_seconds,score_seconds=elapsed))
    return {'records':results}

def main():
    try:
        url='https://archive.ics.uci.edu/static/public/319/mhealth+dataset.zip'
        with urllib.request.urlopen(url,timeout=35)as response:
            data=response.read(75567984)
        result=one(data)
    except Exception as error:
        result={'stage':'not_collected','error_type':type(error).__name__,'http':getattr(error,'code',None)}
    with open('motion.json','w',encoding='utf-8')as out:
        json.dump(result,out,sort_keys=True,indent=2)

if __name__=='__main__':
    main()
