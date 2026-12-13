"""Join compact historical clocks and independently pinned outcomes. No remote I/O."""
import gzip, hashlib, json, os, csv
from pathlib import Path
from types import SimpleNamespace as NS
for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS']:
    os.environ[k]='1'
import numpy as np

D=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('HEPTA_ARCHIVE_ROOT','.'))
LOCAL=Path(os.environ.get('HEPTA_LOCAL_OUTPUTS',D.parent/'private_outputs'/'e2e'))
PINS={'R13/control/sample.npz':'d48d8d4ebb8eb3ef9a4af42a21b100d02a4b030c57580d836215d797ecea935a',
      'WSP12/quality/panel.npz':'4c7a16808ab17537bcae296efbd4594e958de9027b647f5ead454b82b024cef6',
      'WSP12/hold/score.npz':'10ac20ccccf628489bb0b76af4475fd05d4d57915f4cabd297300ff4a78529ff',
      'WSP12/hold/future.json.gz':'cb54d17041a0eed6cc0c9c4cd6f4fce4ec7448dc7d9457542ede69fe30d33752'}
H=3600000
def pin(key):
    f=ROOT/key
    if hashlib.sha256(f.read_bytes()).hexdigest()!=PINS[key]:
        raise ValueError(f'unexpected source {key}')
    return f

def dump(name, data):
    def convert(x):
        return x.tolist() if isinstance(x,np.ndarray) else x.item()
    (D/name).write_text(json.dumps(data,indent=2,default=convert,allow_nan=False)+'\n')

def csvout(name,rows):
    with (D/name).open('w',newline='') as f:
        w=csv.DictWriter(f,rows[0]);w.writeheader();w.writerows(rows)

def panels():
    s,u,h=(dict(np.load(pin(k),allow_pickle=False)) for k in list(PINS)[:3])
    f=json.loads(gzip.decompress(pin('WSP12/hold/future.json.gz').read_bytes()))
    future={r[0]:dict(zip(f['schema'],r)) for r in f['rows']}
    assert len(future)==431
    refs={}
    for p in 'NSYWXZ':
        t=u[p+'_t'][u[p+'_id']]-u[p+'_age']
        for ts,z,y,path in zip(t,u[p+'_z'],u[p+'_lab'],u[p+'_path'],strict=True):
            assert ts not in refs
            refs[ts]=(z,y,path[:7])
    for ts,z,y in zip(h['ts'][h['ts']>0],h['z'],h['y'][h['ts']>0],strict=True):
        assert ts not in refs
        row=future[ts]
        if y>=0:assert row['class7']==y
        path=[row.get(k,-1) for k in ['first','first_ms','up','down','total','signed','reset_both']]
        refs[ts]=(z,y,path)
    result={}
    for p in 'TAYWXZ':
        b=NS(**{k[2:]:s[k] for k in s if k.startswith(p+'_')})
        b.tag=p;b.mark=b.t[b.ix];b.n=len(b.mark);b.hour=b.t[::4]//H
        assert np.all(np.diff(b.t.reshape(-1,4),axis=1)==900000)
        assert np.all(b.t.reshape(-1,4)//H==b.hour[:,None])
        z,y,path=map(np.asarray,zip(*(refs[ts] for ts in b.mark-b.age),strict=True))
        assert np.array_equal(z,b.z)
        if p=='A':
            np.testing.assert_equal(h['pay'][32:],b.pay)
        assert np.all((y<0)==(path[:,1]<0)) and np.all((y<0)==(path[:,6]<0))
        assert np.all((b.age>=0)&(b.age<=5000))
        b.y=y;b.path=path
        result[p]=b
    T=result.pop('T')
    for b in result.values():
        assert T.t.max()+311000<b.t.min()-690000
    assert len(set(np.concatenate([b.hour for b in result.values()])))==204
    return T,result

def signal(b):
    ang=b.mark%(24*H)*(2*np.pi/(24*H))
    slot=b.ix%4
    # All features use inputs at the decision or the preceding 900-second slot
    # in the same episode. A missing predecessor cannot cross into another hour.
    prior=np.r_[False,(np.diff(b.ix)==1)] & (slot!=0)
    assert (b.mark[prior]-np.roll(b.mark,1)[prior]==900000).all()
    u={'clock':np.c_[np.cos(ang),np.sin(ang),np.cos(2*ang),np.sin(2*ang),
                      np.cos(slot*np.pi/2),np.sin(slot*np.pi/2),prior],
       'liquidity':np.c_[b.cost,np.log1p(b.age)],
       'PRICE':np.c_[b.z-b.z.mean(1,keepdims=True),b.z.mean(1)],
       'F':(b.code%2)[:,None],
       'R':(b.code//2)[:,None],
       'B':np.c_[b.post[:,0],np.log(b.post[:,2].clip(1.e-12))]}
    for k,v in list(u.items()):
        if k!='clock':
            u['diff_'+k]=np.where(prior[:,None],v-np.roll(v,1,0),0.)
    return u

def design(T):
    b=signal(T);X=np.column_stack(list(b.values()))
    mu=X.mean(0);sd=X.std(0).clip(.01)
    names=[k for k,v in b.items() for i in range(v.shape[1])]
    masks={'full':np.ones(len(names),bool)}
    masks['clock_liquidity']=np.array([k in ('clock','liquidity','diff_liquidity') for k in names])
    for key in ('PRICE','F','R','B'):
        masks['no_'+key]=np.array([k not in (key,'diff_'+key) for k in names])
    masks['no_diff']=np.array([not k.startswith('diff_') for k in names])
    def get(b):
        x=np.column_stack(list(signal(b).values()))
        return ((x-mu)/sd).clip(-4,4)
    return get,masks,dict(center=mu,scale=sd,features=names)

def targets(b):
    y=b.y;obs=y>=0;g=b.pay[b.ix,1,0].clip(-4.,4.)
    f=b.path[:,0];t=b.path[:,1]
    def masked(v):return np.where(obs,v,np.nan)[:,None]
    return {'PRICE7':np.where(obs[:,None],np.eye(7)[y],np.nan),
            'fast_hit':masked((t>0)&(t<=60000)),'hit':masked(t>0),
            'reset':masked(b.path[:,6]),'first_sign':masked(f),
            'terminal_sign':masked(np.sign(y-3)),
            'coverage':np.isfinite(b.pay[b.ix]).all((1,2)).astype(float)[:,None],
            'direction_bp':g[:,None],'magnitude_bp':abs(g[:,None])}

def inventory(T,P):
    rows=[]
    for b in [T,*P.values()]:
        rows.append(dict(panel=b.tag,hours=len(b.hour),utc_hours=len(np.unique(b.hour)),inputs=b.n,
                         known=(b.y>=0).sum(),complete=np.isfinite(b.pay[b.ix]).all((1,2)).sum(),
                         previous_same_hour=signal(b)['clock'][:,-1].sum().astype(int)))
    return rows

if __name__=='__main__':
    T,P=panels()
    print(inventory(T,P))
