"""Fixed routing cost HARTH analysis on already seen people. Logacjov et al., UCI 10.24432/C5NC90, CC BY 4.0."""
import os
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[var]='1'
import random,io,hashlib,json,re,sys,zipfile,time,urllib.request,statistics,traceback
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
        models={arm:train(z[trainmask],y[trainmask],g[trainmask],arm)for arm in 'SVW'}
        all_pred=np.stack([decide(live,arm,models[arm])for arm in 'SVW'])
        results.append(measure(live,models,all_pred,202612290269+parity,bool(parity)))
    return dict(stage='complete',source=h(raw),window_sha=h(x.tobytes()),y=h(y.tobytes()),g=h(g.tobytes()),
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
    import zlib,base64
    with open('layout_a.b64','wb')as f:f.write(base64.b64encode(zlib.compress(json.dumps(result,sort_keys=True,separators=(',',':')).encode(),9)))

if __name__=='__main__':main()
