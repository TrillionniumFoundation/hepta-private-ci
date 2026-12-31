"""CPU reader, portable 0.5B / 1B matrix overlays and bounded host demonstration."""
import sys,json,argparse,hashlib
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
if (D/'kernels.py').exists():sys.path.insert(0,str(D))
else:sys.path[:0]=[str(D.parent/k) for k in ('joint_portable','quantity_language')]
import kernels as K
from lex import Field
import correct,vocab
HERE=Path(vocab.__file__).resolve().parent
check=K.check

def weights(key,version):
    obj=K.load(key)
    _,bits,*_=obj
    ref=None
    if version:
        check(version in (1,2),'unknown overlay')
        mod=vocab if version==1 else correct
        ref=json.loads((HERE/('GRAFT.json' if version==1 else 'REVISION.json')).read_bytes())[key]
        check(K.sha(bits)==ref['parent_image'] and not bits[29,811:2048].any(),'parent')
        bits[29,811:2048]=mod.field()
        check(K.sha(bits)==ref['image'],'revised image')
    return obj,ref

def tensor(pages,shape):
    out=np.empty(shape,'<f4')
    off=0
    for t in pages:
        out.ravel()[off:off+t.size]=t.ravel()
        off+=t.size
    check(off==out.size and np.isfinite(out).all(),'page')
    return out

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

def dense(obj,ref,ids):
    # Streaming full matrix multiplication. The target bit field is never used to classify an address.
    m,bits,q,inv,c=obj
    L,d,_=bits.shape
    n=len(ids)
    it=iter(K.tensors(obj,K.Portable()))
    count=0
    def get(expected):
        nonlocal count
        name,shape,_,pages=next(it)
        check(name==expected,'order')
        count+=1
        a=tensor(pages,shape)
        if name=='blocks.29.out.weight' and ref:check(K.sha(a)==ref['overlay'],'patch')
        return a
    def linear(x,k):
        y=x@get(k+'.weight').T
        return y+get(k+'.bias')
    y=linear(pairs(ids,d),'input_projection')
    for i in range(L):
        t=f'blocks.{i}.'
        z=y/np.sqrt((y*y).mean(1,keepdims=True)+1e-6)
        v=linear(z,t+'drive')
        dt=.05+.95*logistic(linear(z,t+'time'))
        mask=logistic(linear(z,t+'gate'))
        a=b=np.full((n,d),.5,dtype='<f4')
        for rows in (slice(0,n),slice(n,None)):
            b,a=step(v[rows],dt[rows],b,a)
            mask[rows]*=6*(b-.375)
        y+=np.float32(1/np.sqrt(L))*linear(mask,t+'out')
        check(y.dtype==np.float32 and np.isfinite(y).all(),'state')
    score=np.hstack([linear(y,'heads.'+k) for k in m['order']])[n:]
    check(next(it,None) is None and count==L*8+16,'incomplete')
    return score

def project(obj,ref,which=29):
    """Read one complete type using the same matching-block reduction as the repository."""
    m,bits,q,inv,c=obj
    L,d,_=bits.shape
    n=d//128
    a,beta,gamma,scale,tb,gb=c
    prod=K.Portable()
    e=K.response(bits[which],inv,scale,prod)
    out=tensor(K.out_pages(q[:,32:],e,prod),(d,d))
    if ref and which==29:check(K.sha(out)==ref['overlay'],'overlay tensor')
    lift=q[:,:32].astype('<f4')
    reader=q[:,32:].T.astype('<f4')*4096
    ids=d*which+np.arange(d)
    x=pairs(ids,d)
    sources=x[:d:128]
    u=sources@lift.T
    v=x[d:d+128]@lift.T
    base=v@reader.T
    drive=prod(sources.astype('f8')*a,q[:,:32].T).astype('<f4')
    time=prod(sources.astype('f8')*(.25*a),q[:,:32].T).astype('<f4')
    gate=prod(K.gate(which,d,beta,gamma),q[:,:32].T).astype('<f4')
    def norm(z):return z/np.sqrt((z*z).mean(1,keepdims=True)+1e-6)
    u=norm(u);v=norm(v)
    A=B=np.full((n,n),.5,dtype='<f4')
    B,A=step(u@drive.T,.05+.95*logistic(u@time.T+np.float32(tb)),B,A)
    B,A=step((v@drive.T)[None],(.05+.95*logistic(v@time.T+np.float32(tb)))[None],B[:,None],A[:,None])
    mask=logistic(v@gate.T+np.float32(gb))
    kernel=(reader.astype('f8')@out.astype('f8')).reshape(28,n,128)/np.sqrt(L)
    z=np.einsum('iqs,qj,csj->iqc',(6*(B-.375)).astype('f8'),mask.astype('f8'),kernel,optimize=True)
    value=np.asarray(z+base[None],dtype='<f4').reshape(d,28)
    check(abs(value).min()>.9,'unreadable')
    return out,value

def report(key,version,addresses=None,words=None,save=None):
    obj,ref=weights(key,version)
    m,t,*_=obj;L,d,_=t.shape
    block,score=project(obj,ref)
    read=(score>0).astype('u1')
    check(np.array_equal(read,t[29]),'read error')
    res=dict(tier=key,edition=version,parent_manifest=K.MANIFEST[key],tensor=K.sha(block),
             projected_read=K.sha(read),minimum=float(abs(score).min()),image=K.sha(t),external_actions=0)
    if save:
        with Path(save).open('xb') as f:f.write(block.tobytes())
    if words:
        check(version>0,'language weights missing in base edition')
        scratch=np.zeros_like(t);scratch[29]=read
        lex=Field(scratch)
        res['entries']={k:list(lex.cues(k)) for k in words}
        res['storage_change']={r:lex.change(r,'B',True,False,False,False) for r in ('IN','OUT')}
    if addresses:
        ids=np.asarray(addresses,dtype='i8')
        z=dense(obj,ref,ids)
        ok=ids<d*L
        check(abs(z[~ok]).max(initial=0)<.01,'unknown tag')
        check(abs(z[ok]).min(initial=1)>.9 and np.array_equal(z[ok]>0,t.reshape(-1,28)[ids[ok]]),'wrong replay')
        res['dense']=[dict(address=int(i),word=(int((row>0)@(1<<np.arange(28))) if valid else None),
                    low=float(abs(row).min()),peak=float(abs(row).max())) for i,row,valid in zip(ids,z,ok)]
    return res
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tier',choices=('05','10'),default='05')
    parser.add_argument('--edition',type=int,choices=(0,1,2),default=2)
    parser.add_argument('--address',type=int,nargs='+')
    parser.add_argument('--cue',nargs='+')
    parser.add_argument('--export-layer',type=Path)
    args=parser.parse_args()
    print(json.dumps(report(args.tier,args.edition,args.address,args.cue,args.export_layer),
                     indent=1,sort_keys=True,ensure_ascii=False))
