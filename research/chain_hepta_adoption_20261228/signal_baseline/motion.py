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


def fit(z,y,train):
    x=z[train]
    u,s=x.mean(0),x.std(0)
    s=np.where(s<1e-6,1,s)
    x=(x-u)/s
    target=np.eye(int(y.max())+1)[y[train]]
    prior=target.mean(0)
    gram=x.T@x+len(x)*0.01*np.eye(x.shape[1])
    weights=np.linalg.solve(gram,x.T@(target-prior))
    return u,s,weights,prior


def evaluate(z,mask,params):
    mean,sd,w,prior=params
    logits=((z[mask]-mean)/sd)@w+prior
    if not np.isfinite(logits).all():raise ValueError('scores')
    return logits.argmax(1)


def hits(y,mask,pred):
    return int(np.count_nonzero(y[mask]==pred))


def run_study(x,y,g,folds):
    start=time.monotonic()
    metrics=[]
    for i in range(folds):
        test=(g-1)//2==i
        val=(g-1)//2==(i+1)%folds
        train=~(test|val)
        a=x[train].astype(np.float64)
        avg=a.mean((0,1))
        sd=a.std((0,1))
        z=(np.clip((x.astype(np.float64)-avg)/sd,-5,5)/5).astype('<f4')
        row={'fold':i,'n':[int(b.sum())for b in (train,val,test)],'input':h(z[test].tobytes())}
        t=time.monotonic()
        views=features(z)
        row['seconds_features']=time.monotonic()-t
        outputs=[]
        for name,view in views.items():
            t=time.monotonic()
            par=fit(view,y,train)
            duration=time.monotonic()-t
            v=evaluate(view,val,par)
            p=evaluate(view,test,par)
            outputs.append(p)
            t_y=y[test]
            good=(t_y==p)
            row[name]={
                'seconds_fit':duration,'head_bytes':sum(a.nbytes for a in par),
                'dim':view.shape[1],'validation_hits':hits(y,val,v),'hits':hits(y,test,p),
                'out':h(p.astype('<i8').tobytes()),
                'by_subject':[[int(n),int((good&(g[test]==n)).sum()),int((g[test]==n).sum())]for n in np.unique(g[test])],
                'by_class':[[int((good&(t_y==c)).sum()),int((t_y==c).sum())]for c in range(int(y.max())+1)]}
        good_a,good_b=[p==y[test]for p in outputs]
        row['improved']=int(np.sum(~good_a&good_b))
        row['declined']=int(np.sum(good_a&~good_b))
        metrics.append(row)
    return {'measurements':metrics,'seconds':time.monotonic()-start}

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
