"""Offline single-pass evaluator for the exported files. No build-time modules or task keys."""
from pathlib import Path
from hashlib import sha256
import json,sys,io
import numpy as np
PINS={"ten_parent":"35115988212a2a8606a9bf6be2f7489da2933678113577f49fe9f0f6e5ad022a","ten_linked":"4874984a7578775f54287916a85e36d2f2d8719149b4ecd8d17a3cd55af68d92"}
def sha(b):return sha256(b).hexdigest()
def check(t,s):
    if not t:raise ValueError(s)

class Reader:
    def __init__(self,folder,key):
        self.folder=folder
        raw=(folder/'manifest.json').read_bytes()
        check(sha(raw)==PINS[key],'manifest')
        self.manifest=json.loads(raw)
        self.source=iter(self.manifest['tensors'])
        self.n=self.k=0

    def get(self,expected):
        info=next(self.source)
        check(info['name']==expected,'order')
        a=np.empty(info['numel'],'<f4')
        j=0
        for c in info['chunks']:
            name=f'chunk_{self.k:08d}.npy'
            file=self.folder/name
            check(c['file']==name and c['offset']==j and not file.is_symlink(),'layout')
            payload=file.read_bytes()
            check(sha(payload)==c['sha256'] and len(payload)==c['file_bytes'],'page bytes')
            t=np.load(io.BytesIO(payload),allow_pickle=False)
            check(t.dtype==a.dtype and t.shape==(c['count'],),'chunk type')
            a[j:j+t.size]=t
            j+=t.size
            self.k+=1
        check(j==a.size and sha(a)==info['payload_sha256'] and np.isfinite(a).all(),'tensor')
        self.n+=j
        return a.reshape(info['shape'])

    def done(self):
        check(self.k==3208 and self.n==996692508 and next(self.source,None) is None,'partial read')

def logistic(x):
    r=np.exp(-abs(x))
    return np.where(x<0,r,1.)/(1.+r)
def step(x,t,b,a):
    u = .825-x
    y = u.clip(min=0)
    r = np.exp(-y)
    d = -np.expm1(-y)
    g = d*d*((469/2474)*(2+r)+(2944/11133)*(3+2*r+r*r))+(640/3711)*(y*(r*r)*(r*r)-d)
    p = (1+3*y)*np.exp(-3*y)
    f = np.where(u>=0,(.625+.5*y)*(r*r),1-.375*np.exp(2*np.minimum(u,0)))
    lam = .5+f
    eq = .5/lam
    h = (3*g.clip(0,1)+9*p.clip(0,1)+4*eq*f)/16
    e = np.exp(-.75*t)
    w = np.exp(-lam*t)
    gap = (lam-.75)*t
    small = abs(gap)<1e-4
    v = np.where(small,gap,0)
    integral = t*np.where(small,e*(1+v*(-.5+v*(1/6-v/24))),
                np.where(gap>=0,e,w)*(-np.expm1(-abs(gap))/np.where(small,1,abs(gap))))
    m = .1875*f*integral
    return e*b+m*a+(-np.expm1(-.75*t)*h-m*eq),w*a+(-np.expm1(-lam*t)*eq)

def pairs(ids,width):
    ids=np.asarray(ids,dtype='i8')
    n=len(ids)
    tags=[12,13,14,15,16]+([31] if width==2560 else [])
    check(ids.ndim==1 and 0<n<=5000 and ids.min()>=0 and ids.max()<width*2**len(tags),'address')
    a=np.zeros((2*n,32),'<f4')
    src=(ids%width)//128
    coords=np.array(list(range(12))+[17,18,19,27,28,29,30,0])
    a[np.arange(n),coords[src]]=np.where(src==19,-1,1)
    a[n:,tags]=2*((ids[:,None]//width>>np.arange(len(tags)))&1)-1
    a[n:,20:27]=2*((ids[:,None]>>np.arange(7))&1)-1
    return a


def test(root):
    R=[Reader(root/k,k) for k in ('ten_parent','ten_linked')]
    row=np.arange(64*4)
    broad=row//4*2560+640*(row%4)+(row*151+67)%640
    window=34*2560+np.arange((50336-768)//28,(50336+27)//28)
    extension=34*2560+np.r_[np.arange(25248//28,(32736+27)//28),np.arange(61464//28,(70816+27)//28)]
    ids=np.unique(np.r_[window,broad,extension]).astype('<i8')
    n=len(ids)
    ok=ids<38*2560
    delta={}
    def get(name):
        a,b=[r.get(name) for r in R]
        if a.tobytes()!=b.tobytes():
            change=a.view('u4')!=b.view('u4')
            delta[name]=[int(change.sum()),int(change.any(0).sum())]
            return [a,b]
        return [a,a]
    def linear(x,k):
        u,v=get(k+'.weight'),get(k+'.bias')
        y=x[0]@u[0].T+v[0]
        if x[0] is x[1] and u[0] is u[1] and v[0] is v[1]:return [y,y]
        return [y,x[1]@u[1].T+v[1]]
    def each(f,*args):
        a=f(*(v[0] for v in args))
        if all(v[0] is v[1] for v in args):return [a,a]
        return [a,f(*(v[1] for v in args))]
    def mask(v,t,g):
        dt=.05+.95*logistic(t)
        m=logistic(g)
        a=b=np.full((n,2560),.5,dtype='<f4')
        for rows in (slice(0,n),slice(n,None)):
            b,a=step(v[rows],dt[rows],b,a)
            m[rows]*=6*(b-.375)
        return m
    y=linear([pairs(ids,2560)]*2,'input_projection')
    for i in range(38):
        prefix=f'blocks.{i}.'
        z=each(lambda s:s/np.sqrt((s*s).mean(1,keepdims=True)+1e-6),y)
        m=each(mask,*(linear(z,prefix+k) for k in ['drive','time','gate']))
        y=each(lambda s,t:s+np.float32(1/np.sqrt(38))*t,y,linear(m,prefix+'out'))
        check(all(v.dtype==np.float32 and np.isfinite(v).all() for v in y),'state')
    heads=[linear(y,'heads.'+h) for h in R[0].manifest['metadata']['order']]
    p,q=[np.hstack(v)[n:].copy() for v in zip(*heads)]
    for r in R:r.done()
    check(list(delta)==['blocks.34.out.weight'] and delta['blocks.34.out.weight'][1]==540,'weight difference')
    flip=(p[ok]>0)!=(q[ok]>0)
    ix,j=np.nonzero(flip)
    pos=(ids[ok][ix]-34*2560)*28+j
    check(len(pos)==116 and pos.min()>=50336-768 and pos.max()<50336,'edit')
    check(sha(pos.astype('<i8'))=='eec6d27157ab18d8c453f252b73409467ce91d2af494a2278a91953c18561004','position')
    seq=np.searchsorted(ids,extension)
    def extra(t):
        y=(t[seq]>0).astype('u1')
        cut=(32736+27)//28-25248//28
        v=y[cut:].ravel()
        offset=61464%28
        bits=np.r_[y[:cut].ravel()[25248%28:25248%28+7488],v[offset:offset+9352]]
        control=np.packbits(bits[-488:],bitorder='little').tobytes()
        check(sha(bits)=='c424d6f67d61057c2a158843c0d199839e77695745a4b34857a12c39a31e4226','ten')
        check(sha(control)=='d046d387b4754ca79009be45e20ba848813351af5a2b7aff8cb00eaa02583e86','code')
        return [sha(bits),sha(control)]
    a,b=extra(p),extra(q)
    check(a==b,'paired')
    low=min(float(abs(t[ok]).min()) for t in (p,q))
    high=max(float(abs(t[~ok]).max()) for t in (p,q))
    check(low>.9 and high<.01,'margin')
    return dict(weight_delta=delta,ids=sha(ids),window=len(window),extension=len(extension),readback=a,addresses=n,
                valid=int(ok.sum()),invalid=int((~ok).sum()),selected_flip_count=len(pos),
                flip_indices=sha(pos.astype('<i8')),low=low,peak=high,
                scores=[sha(a) for a in (p,q)],unchanged_score_drift=float(abs(p[ok]-q[ok])[~flip].max()))

if __name__=='__main__':
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True,indent=1))
