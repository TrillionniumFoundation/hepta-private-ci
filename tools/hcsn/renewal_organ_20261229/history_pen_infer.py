"""Preset PenDigits strokes, arithmetic ablations and a separate trained-checkpoint control."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import base64,hashlib,math,json,sys
from pathlib import Path
import numpy as np
Q=1<<24;P=1<<27;A=1<<30
WEIGHTS=((1073741824,-662337939,68093890,-2800249,61691,-846,8),
         (1192627307,-245224161,15126659,-444328,7613,-85,1))
HEADINGS=((1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1))
BANK=np.asarray([[16*x,16*y,b]for b in (32,64,96)for x,y in HEADINGS],dtype=np.int64)
def require(cond):
    if not cond:raise ValueError('unverified input, range or shape')
def sha(b):return hashlib.sha256(b).hexdigest()
def write(path,b):
    with path.open('xb')as f:f.write(b)
def packed(d):return (json.dumps(d,separators=(',',':'))+'\n').encode()
# Points x,y from 0 to 9. Vertical coordinate increases upwards.
# Bars are fast strokes between disconnected components.
STROKES={
1:('05 27 59 69 67 50','04 47 89 80','05 48 89 30','06 38 69 88 85 30',
   '07 49 89 56 00','69 00','09 90','59 50','38 68 79 80',
   '05 38 59 50 00 90','05 59 60 20 90','16 59 40 10 90','15 59 20 90'),
2:('06 18 39 69 88 86 74 00 90','07 28 59 88 96 85 10 90',
   '07 48 79 98 96 85 21 00 40 91','06 29 69 87 74 32 00 90',
   '05 17 39 77 76 63 31 10 00 11 40 90','07 29 58 77 54 11 00 11 31 61 80 90',
   '05 17 49 77 65 22 00 02 12 21 50 90','08 59 98 96 02 00 41 92',
   '06 18 39 69 87 75 31 11 00 21 90','06 29 59 78 66 12 00 20 91'),
3:('07 29 69 88 86 55 35 65 94 92 70 30 01','08 49 99 55 34 64 93 91 60 10',
   '08 59 98 87 45 24 65 94 92 70 40 00','06 18 49 78 75 44 34 55 84 93 71 40 01',
   '08 39 89 45 74 92 60 01','07 39 78 96 64 32 54 82 61 10',
   '09 79 87 55 64 92 70 30 00','09 59 78 56 34 75 93 80 30 00'),
4:('39 03 93 | 79 60','29 03 93 | 69 70','59 13 94 | 69 50',
   '29 03 83 93 75 79 60','39 03 83 | 67 60','49 04 94 | 78 60',
   '79 03 93 | 69 50','89 03 93 75 79 60','79 03 92 72 69 60',
   '69 00 94 | 69 60','29 04 64 79 70','09 14 94 | 79 60',
   '79 50 | 59 03 93','89 50 | 49 03 93'),
5:('99 19 05 45 74 93 91 60 20 00','98 18 15 55 84 92 70 30 01',
   '99 39 15 04 36 66 95 93 71 30 01','89 29 05 35 74 92 70 30 00',
   '29 05 36 66 95 93 71 30 01 | 19 99','29 05 55 84 92 70 30 01 | 99 19',
   '39 05 46 75 94 82 50 10 | 28 99','99 49 19 05 65 93 71 30 01',
   '99 09 04 45 84 92 60 10','99 19 05 74 92 80 20 01'),
6:('89 69 37 14 02 20 60 82 84 65 35 04','89 46 13 10 50 82 84 65 35 13',
   '89 69 38 16 03 11 30 60 92 94 65 25 04','69 48 16 02 10 40 91 94 65 35 04',
   '79 49 18 06 03 20 60 92 94 75 35 13 11','89 48 25 03 12 30 70 92 94 75 55 13',
   '89 47 02 00 50 92 85 55 24 02','69 27 04 01 30 70 93 75 34 03'),
7:('08 49 99 85 30','08 99 40','09 99 20','07 18 59 99 20',
   '05 18 49 99 40','08 59 99 89 35 00','09 48 98 40','18 38 98 70',
   '08 99 30 | 24 84','07 29 99 20 | 14 85','09 99 30 | 75 24',
   '07 19 99 30 | 13 84','09 99 54 04 84 54 30'),
8:('79 49 28 16 44 82 91 70 40 10 02 34 76 98 89 59',
   '49 18 07 36 84 92 80 50 20 01 13 55 97 88 59',
   '49 78 96 85 23 01 10 50 80 92 64 16 07 19 49',
   '59 28 06 24 82 91 70 30 01 02 34 76 88 69',
   '59 88 96 64 12 00 40 80 92 84 36 17 28 59',
   '55 18 29 59 88 86 44 03 01 20 60 92 74 55',
   '55 86 98 69 29 07 16 54 82 90 60 20 01 13 55'),
9:('88 69 39 17 05 14 44 75 98 99 81 60','89 49 18 07 14 45 77 89 91 80',
   '89 59 28 06 04 44 85 99 50','88 69 39 17 06 14 35 87 98 40',
   '99 59 18 06 15 45 77 99 50 20','88 59 28 06 04 55 87 99 82 60 30 01',
   '89 49 19 06 04 45 86 99 82 60 20','87 69 39 07 15 36 86 99 80',
   '85 98 79 49 18 06 24 55 87 99 30','19 06 24 65 99 60',
   '26 47 78 96 85 44 14 06 17 59 89 96 83 60')}
def write_strokes():
    curves=[]
    for y,paths in STROKES.items():
        for path in paths:
            points=[];jumps=[];lift=False
            for token in path.split():
                if token=='|':lift=True;continue
                if points:jumps.append(lift)
                points.append([int(token[0]),int(token[1])]);lift=False
            curves.append((y,points,jumps))
    for direction in (-1,1):
        for i in range(10):
            angle=2*np.pi*(i/10+direction*np.arange(49)/48)
            curves.append((0,np.column_stack([np.cos(angle),np.sin(angle)]),[False]*48))
    items=[];labels=[];locations=[]
    for y,path,jumps in curves:
        points=np.asarray(path,dtype=float)
        low=points.min(0);span=points.max(0)-low
        z=(points-low)/np.maximum(span,1e-12)
        z[:,span==0]=.5
        for width in (.55,.95):
            for speed in ((.28,1.)if any(jumps)else(1.,)):
                a=np.diff(z,axis=0)*[width,1]
                ds=np.linalg.norm(a,axis=1)*np.where(jumps,speed,1.)
                s=np.cumsum(np.r_[0,ds]);s/=s[-1]
                knots=np.arange(8)/7
                nearby=(knots[:,None]+np.arange(-2,3)[None,:]/28).clip(0,1)
                zz=np.stack([np.interp(nearby,s,row) for row in z.T],axis=2)
                items.append(zz[:,2,:]);locations.append(zz);labels.append(y)
    return np.asarray(items),np.asarray(labels),np.asarray(locations)
def ratio(a,b,bits):
    value,t=np.divmod(a,b)
    for _ in range(bits):
        twice=t+t;k=(twice>=b)
        value=2*value+k
        t=twice-b*k
    return value+np.asarray(t+t>=b,np.int64)
def powers(coeff,d):
    v=coeff[-1]
    for b in coeff[-2::-1]:
        v=b+(v*d+Q//2)//Q
    return v
def tick(p,q,d):
    require(d.min()*5>=-Q and d.max()*5<=6*Q)
    c=powers(WEIGHTS[0],d);s=powers(WEIGHTS[1],d)
    u=c*p+((d*s+Q//2)//Q)*q;v=c*q-s*p
    z=np.maximum(abs(u),abs(v))
    require(z.min()>0)
    p=ratio(u,z,27);q=ratio(v,z,27)
    n=p*p+q*q
    return p,q,ratio(2*p*q,n,24),ratio(-2*p*p,n,24)
def bank(seq,feedback):
    p=np.zeros((len(seq),24),dtype=np.int64);q=p+P;old=p;stack=[]
    for x in seq.transpose(1,0,2):
        u=x@BANK[:,:2].T+Q*BANK[:,2]
        if feedback:u+=old-np.roll(old,1,axis=1)
        p,q,a,b=tick(p,q,(u+64)//128)
        stack.append(np.stack([a,b],axis=-1));old=a
    return np.stack(stack,axis=1)
def loss_matrix(a,b):
    u=a.reshape(len(a),-1);v=b.reshape(len(b),-1)
    return ((u*u).sum(1)[:,None]+(v*v).sum(1)[None,:]-2*u@v.T)/v.shape[1]
def phase_distance(raw,proto,feedback):
    seq=np.concatenate([raw,proto],axis=0)
    q24=np.floor((2*seq-1)*Q+.5).astype(np.int64)
    trace=bank(q24,feedback)
    x=trace.astype(np.float64)/Q
    x=x.reshape(len(x),8,48)
    refs=x[len(raw):]
    scale=np.maximum(.0001,refs.var(0).mean(-1))
    normalized=x/np.sqrt(scale[None,:,None])
    return loss_matrix(normalized[:len(raw)],normalized[len(raw):]),sha(trace[:len(raw)].astype('<i4').tobytes())
def geometry(x,y,nearby):
    base=loss_matrix(x,y)
    def angles(z):
        d=np.diff(z,axis=1)
        return d/np.maximum(.1,np.linalg.norm(d,axis=2,keepdims=True))
    a,b=angles(x),angles(y)
    direction=loss_matrix(a,b)
    local=0.
    for j in range(8):
        ds=[loss_matrix(x[:,j,:],nearby[:,j,k,:])+.0015*(k-2)**2 for k in range(5)]
        local+=np.minimum.reduce(ds)/8
    normalized=.45*base/max(y.var(0).mean(),.0001)+.35*local/max(y.var(0).mean(),.0001)+.20*direction/max(b.var(0).mean(),.0001)
    return base,normalized
def direct(raw):
    proto,labels,loc=write_strokes()
    x=raw/100.
    base,geo=geometry(x,proto,loc)
    phase,trace=phase_distance(x,proto,True)
    muted,mute=phase_distance(x,proto,False)
    raw_scores={'position':base,'stroke':geo,'phase':phase,'silent':muted,
                'joint':.75*geo+.25*phase,'joint_silent':.75*geo+.25*muted}
    scores={}
    for name,mat in raw_scores.items():
        scores[name]=np.column_stack([mat[:,labels==i].min(1) for i in range(10)])
    return dict(templates=len(labels),trace=trace,mute=mute,
                template_sha=sha(proto.astype('<f8').tobytes()),pred={k:v.argmin(1)for k,v in scores.items()})
def arrays(state):
    out={}
    for k,rec in state.items():
        b=base64.b64decode(rec['data_base64'],validate=True)
        require(sha(b)==rec['sha256'] and rec['dtype']=='float32_le')
        out[k]=np.frombuffer(b,'<f4').astype(np.float64).reshape(rec['shape'])
    return out
def snapshot(raw,state,mu,sigma,fixed):
    params=arrays(state)
    tokens=(raw-mu)/sigma
    p=np.zeros((len(raw),24),dtype=np.int64);q=p+P
    old=np.zeros((len(raw),48));total=old.copy();temperature=1.1107207345395915
    for x in tokens.transpose(1,0,2):
        u=x@params['input.weight'].T+params['input.bias']+old@params['recurrent.weight'].T
        d=1.4/(1+np.exp(-u))-.2
        if fixed:
            p,q,a,b=tick(p,q,np.floor(d*Q+.5).astype(np.int64))
            old=np.concatenate([a,b],1)/Q
        else:
            root=np.sqrt(np.abs(d));r=np.where(root==0,1,root)
            c=np.where(d>=0,np.cos(root*temperature),np.cosh(root*temperature))
            s=np.where(root==0,temperature,np.where(d>=0,np.sin(root*temperature),np.sinh(root*temperature))/r)
            v=c*p+d*s*q;w=c*q-s*p;norm=np.hypot(v,w)
            p,q=v/norm,w/norm
            old=np.concatenate([2*p*q,2*q*q-2],1)
        total+=old
    features=np.concatenate([total/8,old],1)
    out=(features-features.mean(1,keepdims=True))/np.sqrt(features.var(1,keepdims=True)+1e-5)
    return out@params['head.weight'].T+params['head.bias']
def historical(raw,weights):
    results={}
    for k,v in weights['models'].items():
        exact,converted=[snapshot(raw,v,np.asarray(weights['mu']),np.asarray(weights['sigma']),z) for z in (False,True)]
        center=exact.argmax(1);fixed=converted.argmax(1)
        delta=abs(exact-converted).max(1)
        margin=exact.max(1)-np.partition(exact,-2,axis=1)[:,-2]
        results[k]={'float':center,'fixed':fixed,'peak':float(delta.max()),'median':float(np.median(delta)),
                    'certified':int((margin>2*delta).sum()),'flips':int((center!=fixed).sum())}
    return results
def checksum(y):return sha(y.astype('u1').tobytes())
def output(raw,control):
    hand=direct(raw)
    trained=historical(raw,control)
    out={}
    meta={k:v for k,v in hand.items()if k!='pred'}
    for k,v in hand['pred'].items():out[k]=v
    meta['models']={}
    for k,v in trained.items():
        meta['models'][k]={t:x for t,x in v.items()if t not in ('float','fixed')}
        for arm in ('float','fixed'):out[k+'_'+arm]=v[arm]
    meta['prediction_digests']={k:checksum(v)for k,v in out.items()}
    return meta,out
if __name__=='__main__':
    raw,control,out=map(Path,sys.argv[1:4])
    b=raw.read_bytes()
    require(sha(b)=='bfd62bc6ad99807ff62d55b9a70c89a301f663dc99a433dd80fdbc190f8d0a54')
    x=np.frombuffer(b,'u1').reshape(-1,8,2)
    meta,allpred=output(x,json.loads(control.read_bytes()))
    out.mkdir()
    for k,v in allpred.items():write(out/(k+'.u8'),v.astype('u1').tobytes())
    write(out/'frozen.json',packed(meta))
    print(json.dumps(meta,separators=(',',':')))
