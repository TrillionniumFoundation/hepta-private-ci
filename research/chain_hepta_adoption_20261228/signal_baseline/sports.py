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
