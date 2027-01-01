"""Public UCI DSADS. Confirm segment membership and nine motion channels by order."""
import hashlib, io, json, re, time, urllib.request, zipfile
import numpy as np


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
        url='https://archive.ics.uci.edu/ml/machine-learning-databases/00256/data.zip'
        with urllib.request.urlopen(url,timeout=50)as response:
            data=response.read(170800011)
        if len(data)!=170800010:
            result={'stage':'length','bytes':len(data)}
        else:
            result=reconstruct(data)
    except Exception as error:
        result={'stage':'not_collected','error_type':type(error).__name__,'http':getattr(error,'code',None)}
    with open('sports.json','w',encoding='utf-8')as out:
        json.dump(result,out,sort_keys=True,indent=2)

if __name__=='__main__':
    main()
