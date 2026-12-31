import sys,pathlib,json,collections,gzip,datetime,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sheet_dev import devdata,task,static,quantiles
from sheet_store import same,bounds
def encode(x):
    if type(x)in (datetime.datetime,datetime.date,datetime.time):
        return {'@':type(x).__name__,'t':x.isoformat()}
    raise ValueError('unsupported')
def decode(z):
    if set(z)=={'@','t'}and z['@']in ('datetime','date','time'):return getattr(datetime,z['@']).fromisoformat(z['t'])
    return z
def cache(w):
    p=w/'work/dev_values.json.gz'
    if not p.exists():
        rows=[]
        for i,r,b,ref in devdata(w):
            try:
                f,mi,fi=task(r,b);z=f['targets']
                raw=f['sheets']
                ans,missing,k=static(ref)
                if set(z)&missing or any(t not in ans for t,c in z):continue
            except Exception:continue
            rows.append([f,[ans[t].get(c)for t,c in z]])
        assert len(rows)==251
        p.write_bytes(gzip.compress(json.dumps(rows,default=encode).encode()))
    for f,y in json.loads(gzip.decompress(p.read_bytes()),object_hook=decode):
        f['targets']=list(map(tuple,f['targets']))
        yield f,y
def audit(w):
    rpt=collections.defaultdict(collections.Counter)
    for f,y in cache(w):
        z=f['targets']
        p=[f['sheets'][t].get(c)for t,c in z]
        u=f['instruction'].lower()
        v=set(a for b in f['sheets'].values()for a in b.values())
        t={x for x in y if x is not None}
        changed=[b for a,b in zip(p,y)if not same(a,b)]
        altered=[b for b in changed if b is not None]
        filled=[(a,b)for a,b in zip(p,y)if a is not None]
        one=len({c for c,a in z})==1
        col=len({bounds(a)[1]for c,a in z})==1
        flags={'all':True,'one':one,'col':col,'blank':not filled,'partial':len(filled)>0 and len(filled)<len(z),'full':len(filled)==len(z),'keep':bool(filled)and all(same(a,b)for a,b in filled),'sameSome':any(same(a,b)for a,b in filled),'replace':any(b is not None and not same(a,b)for a,b in filled),'onlyDrop':not altered,'empty':not t,'unique':len(t)==1,'z0':t=={0},'number':all(type(b)in (float,int)for b in t),'string':all(type(b)is str for b in t),'date':any(type(b)in (datetime.datetime,datetime.date,datetime.time)for b in t),'bool':any(type(b)is bool for b in t),'literal':all(b in v for b in altered),'quoted':all(str(b).lower()in u for b in altered),'N':len(z),'Nchanged':len(changed),'Nfilled':len(filled),'Naltered':len(altered),'Nsame':sum(same(a,b)for a,b in filled),'Nliteral':sum(b in v for b in altered),'Nquoted':sum(str(b).lower()in u for b in altered)}
        typ='cell'if f['kind'].lower().startswith('cell')else'other'
        for group in [typ,typ+('blank'if not filled else'filled')]:
            for k,q in flags.items():rpt[group][k]+=int(q)
    return rpt
if __name__=='__main__':print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True))