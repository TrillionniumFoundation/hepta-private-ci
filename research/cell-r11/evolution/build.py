"""Pinned M4 frequency panels using exactly the earlier six learners and schedule."""
import csv,io,hashlib,sys,subprocess,concurrent.futures,gzip,json
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'circuit'))
from extract import np,ts
OID={'Weekly':'8760c8b31bba7da2d2e495ccb06909267a4b900a','Daily':'2393f4c26e7e002b3df8d173d83902ab26596928'}
def rows(repo,f):
    b=subprocess.check_output(['git','-C',repo,'cat-file','blob',OID[f]])
    assert hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()==OID[f]
    rr=csv.reader(io.TextIOWrapper(io.BytesIO(b),encoding='utf-8'))
    next(rr)
    out=[]
    for i,(sid,*r) in enumerate(rr,1):
        assert sid==f[0]+str(i)
        while r and r[-1] in ('','NA'):r.pop()
        if f=='Weekly' or sid in chosen:out.append((sid,[float(x)for x in r]))
    assert i==(359 if f=='Weekly' else 4227)
    assert len(out)==(359 if f=='Weekly' else 192)
    return out
chosen=set(sorted(['D'+str(i)for i in range(1,4228)],key=lambda s:hashlib.sha256(('cell-r11:'+s).encode()).digest())[:192])
def task(item):
    sid,v=item
    assert np.isfinite(v).all()
    x,y=ts.features(np.array(v))
    panels=[]
    constant=[]
    for j,(train,cal,audit) in enumerate(ts.schedule(len(x))):
        assert train.max()<cal.min() and cal.max()<audit.min()
        ab=np.r_[cal,audit]
        if len(set(y[train]))<2:
            pred=np.full((6,len(ab)),y[train[0]])
            constant.append(j+1)
        else:
            seed=int(ts.sha(f"route:{sid}:{j}".encode())[:8],16)
            scale=ts.StandardScaler()
            a,b=scale.fit_transform(x[train]),scale.transform(x[ab])
            pred=np.stack([ts.model(k,seed).fit(a,y[train]).predict(b) for k in ts.ACTIONS])
        s=(pred.T@(1<<np.arange(6)))+64*y[ab-1]+128*y[ab]
        panels.append([len(cal),s.astype('u1').tobytes().hex(),y[train].astype('u1').tobytes().hex(),int(cal[0]-train[-1]-1)])
    return [sid,hashlib.sha256(y.astype('u1').tobytes()).hexdigest(),constant,panels]
if __name__=='__main__':
    for f in sys.argv[2:]:
        with concurrent.futures.ProcessPoolExecutor(4)as ex:out=list(ex.map(task,rows(sys.argv[1],f)))
        buf=gzip.compress(json.dumps(out,separators=(',',':')).encode(),mtime=0)
        (HERE/(f+'.json.gz')).write_bytes(buf)
        print(f,len(out),sum(len(e[2])for e in out),len(buf),hashlib.sha256(buf).hexdigest(),flush=True)
