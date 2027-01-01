"""Secondary crossed HARTH analysis on already seen people. Logacjov et al., UCI 10.24432/C5NC90, CC BY 4.0."""
import os
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[var]='1'
import io,hashlib,json,re,sys,zipfile,time,urllib.request,statistics,traceback
import numpy as np
import pandas as pd

def h(data):return hashlib.sha256(data).hexdigest()
def need(c,why):
    if not c:raise ValueError(why)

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



def get(raw):
    xs=[];ys=[];gs=[];counts=[]
    labels=[1,2,3,4,5,6,7,8,13,14,130,140]
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        ids={}
        for s in z.namelist():
            m=re.search(r'(?:^|/)S([0-9]+)\.csv$',s,re.I)
            if m:
                key=int(m.group(1))
                need(key not in ids,'number')
                ids[key]=s
        need(len(ids)==22,'files')
        for rank,key in enumerate(sorted(ids)):
            cols=['back_'+k for k in 'xyz']+['thigh_'+k for k in 'xyz']
            required=cols+['timestamp','label']
            with z.open(ids[key])as f:
                a=pd.read_csv(f,usecols=lambda k:k.strip().lower() in required)
            a.columns=[k.strip().lower()for k in a.columns]
            need(set(a.columns)==set(required),'columns')
            timecol=pd.to_datetime(a['timestamp'],errors='coerce',format='mixed').to_numpy(dtype='datetime64[ns]')
            v=a[cols].to_numpy(dtype=np.float64)
            y=a['label'].to_numpy(dtype=np.float64)
            starts=np.arange(0,len(a)-124,500)
            idx=starts[:,None]+np.arange(125)[None,:]
            stamp=timecol[idx]
            dt=np.diff(stamp,axis=1)/np.timedelta64(1,'ms')
            ok=((dt>0)&(dt<=40)).all(1)&np.isfinite(v[idx]).all((1,2))&(y[idx]==y[starts,None]).all(1)&np.isin(y[starts],labels)
            sub=v[idx[ok]]
            need(len(sub)>0,'participant')
            segment=np.concatenate((sub[:,:,:3]-sub[:,:,:3].mean(1,keepdims=True),sub[:,:,3:],sub[:,:,:3]),axis=-1)
            xs.append(segment.astype('<f4'))
            ys.extend([labels.index(int(label))for label in y[starts[ok]]])
            gs.extend([rank]*len(sub))
            counts.append([rank,len(a),len(starts),len(sub)])
    return np.concatenate(xs),np.array(ys,dtype='<i8'),np.array(gs,dtype='<i8'),counts,labels

def transform(z,arm):
    return np.vstack([features(t)['spectrum'] if arm in 'SKV' else descriptors(t) for t in np.array_split(z,(len(z)+511)//512)])
def train(z,y,g,arm):
    x=transform(z,arm)
    if arm in 'NK':return features_fit(x,y,g,12)
    if arm in 'WV':
        w=1./np.sqrt(np.bincount(y,minlength=12)[y])
        w/=w.sum()
        u=w@x
        sd=np.sqrt(w@((x-u)**2));s=np.where(sd<1e-6,1,sd)
        a=(x-u)/s
        t=np.eye(12)[y]
        prior=w@t
        A=a.T*w
        beta=np.linalg.solve(A@a+.01*np.eye(a.shape[1]),A@(t-prior))
        return u,s,beta,prior
    u=x.mean(0);sd=x.std(0);s=np.where(sd<1e-6,1,sd)
    x=(x-u)/s
    t=np.eye(12)[y];p=t.mean(0)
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

def run(raw):
    need(h(raw)=='2ab54d6b11467ddbe998dfb60355f9f1ae181b0af7a89e7c78bb7af2cf16b64a','original')
    x,y,g,grid,labels=get(raw)
    results=[]
    for parity in range(2):
        test=g%2==parity;trainmask=~test
        a=x[trainmask].astype('float64')
        u=a.mean((0,1));s=a.std((0,1));need((s>0).all(),'variation')
        z=(np.clip((x.astype('float64')-u)/s,-5,5)/5).astype('<f4')
        live=z[test];subject=g[test];target=y[test]
        clocks={};models={};decisions={}
        for arm in 'SLNKVW':
            start=time.monotonic()
            models[arm]=train(z[trainmask],y[trainmask],g[trainmask],arm)
            clocks[arm]=dict(fit=time.monotonic()-start,model_bytes=sum(k.nbytes for k in models[arm]),times=[])
            decide(live[:32],arm,models[arm])
        for order in (('SLNKVW','NKVWSL','VWSLNK') if parity==0 else ('WVKNLS','KNLSWV','LSWVKN')):
            for arm in order:
                start=time.monotonic()
                pred=decide(live,arm,models[arm])
                clocks[arm]['times'].append(time.monotonic()-start)
                if arm in decisions:need(np.array_equal(decisions[arm],pred),'agreement')
                decisions[arm]=pred
        mask=sum((decisions[arm]==target).astype(int)*(1<<i)for i,arm in enumerate('SLNKVW'))
        bins=[[int(person),label,*np.bincount(mask[(subject==person)&(target==j)],minlength=64).tolist()]
            for person in np.unique(subject) for j,label in enumerate(labels)]
        for row in bins:row[2:]=[[j,n]for j,n in enumerate(row[2:]) if n]
        results.append(dict(parity=parity,train=sorted(map(int,np.unique(g[trainmask]))),n=len(live),
            test_sha=h(live.tobytes()),clocks=clocks,predictions={a:h(p.tobytes())for a,p in decisions.items()},bins=bins))
    return dict(stage='complete',source=h(raw),size=len(raw),window_sha=h(x.tobytes()),y=h(y.tobytes()),g=h(g.tobytes()),
            versions=[sys.version.split()[0],np.__version__,pd.__version__],grid=grid,labels=labels,folds=results)

def main():
    try:
        url='https://archive.ics.uci.edu/static/public/779/harth.zip'
        with urllib.request.urlopen(url,timeout=95)as response:
            raw=response.read(345000001)
        need(len(raw)<=345000000,'download')
        result=run(raw)
    except Exception as e:
        result=dict(stage='incomplete',reason=type(e).__name__,http=getattr(e,'code',None),line=traceback.extract_tb(e.__traceback__)[-1].lineno,
                    detail=str(e)[:65] if isinstance(e,(ValueError,zipfile.BadZipFile))else '')
    with open('cross.json','w',encoding='utf8') as f:json.dump(result,f,sort_keys=True,indent=1)

if __name__=='__main__':main()
