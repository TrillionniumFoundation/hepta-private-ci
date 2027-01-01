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
        results.append(phase_trial(z[trainmask],y[trainmask],live,target,subject,labels,bool(parity)))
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
    with open('stride_a.b64','wb')as f:f.write(base64.b64encode(zlib.compress(json.dumps(result,sort_keys=True,separators=(',',':')).encode(),9)))

if __name__=='__main__':main()
