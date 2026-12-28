"""Unscaled Q24, rescaled packets, f32 and fully fixed-point HX decoder."""
from .openloop import apply, sequences, A,C,D,np,Path,HERE,save, argparse
from flow.kernel import SCALE, LOOK, CENTER, EPS, DT

Q=1<<24
MAX=8*Q


def check(x):
    a=np.asarray(x)
    if a.dtype.kind not in 'iu':
        raise TypeError("Q24 code must be integral")
    if np.any(a>MAX) or (a.dtype.kind=='i' and np.any(a < -MAX)):
        raise OverflowError("Q24 range")
    # Widen before arithmetic. Narrow integer arrays would otherwise
    # overflow before the output range test sees the product.
    return a.astype(np.int64,copy=False)


def encode(x):
    x=np.asarray(x)
    if x.dtype.kind not in 'iuf':
        raise TypeError("Q24 input must be real")
    if (not np.all(np.isfinite(x)) or np.any(x>8) or
            (x.dtype.kind!='u' and np.any(x < -8))):
        raise OverflowError("Q24 range")
    # Exactly represent all accepted integral and low-precision inputs
    # before scaling by the power of two.
    x=x.astype(np.result_type(x.dtype,np.float64),copy=False)
    return check(np.rint(x*Q).astype(np.int64))


def mul(x,y):
    v=check(x)*check(y)
    q=v//Q
    r=v-q*Q
    return check(q+((r>Q//2)|((r==Q//2)&((q&1)!=0))))


def shifted(L):
    i=int((CENTER+8)*SCALE)
    t=(CENTER+8)*SCALE-i
    a,b,c,d=LOOK[i,:4]
    _,v,w,r=1.5*LOOK[i,4:]
    z=SCALE/L
    return np.array([a+t*(b+t*(c+d*t)),z*(b+2*t*c+3*t*t*d),z*z*(c+3*t*d),z**3*d,
                     SCALE*(v+2*t*w+3*t*t*r),SCALE*z*(w+3*t*r),SCALE*z*z*r])


def linear_filter(x):
    u=x.copy()
    h=np.zeros_like(x[:,0])
    for i in range(1,x.shape[1]):
        p=x[:,i-1]
        u[:,i]-=A*p+DT*h
        h=D*h+C*p
    return u/DT


def float_cell(x,L,center):
    u=linear_filter(x)
    z=np.zeros_like(x[:,0])
    out=[]
    if center:
        a,b,c,d,e,f,g=shifted(L).astype('f')
        h=z.copy()
    else:
        table=LOOK.astype('f')
        def raw(y):
            coord=(y+.1+8.)*256.
            j=coord.astype('i')
            r=coord-j.astype('f')
            a,b,c,d,e,f,g,l=np.moveaxis(table[j],-1,0)
            return a+r*(b+r*(c+r*d)),1.5*(e+r*(f+r*(g+r*l)))
        h=raw(z)[1]
    for q in u.swapaxes(0,1):
        if center:
            assert np.max(abs(z))<.001*L
            k=a+z*(b+z*(c+z*d))
            risk=z*(e+z*(f+z*g))
        else:
            k,risk=raw(z)
        z,h=z+DT*(-k*z-risk+h+q),h+DT*EPS*(risk-h)
        assert z.dtype==np.float32 and h.dtype==np.float32
        out.append(z)
    return np.stack(out,1)


def fixed_cell(x,L):
    assert L>=8192
    a,b,c,d,e,f,g=encode(shifted(L))
    lin,lag,retain,dt,slow=encode([A,C,D,DT,DT*EPS])
    z=np.zeros_like(x[:,0]);h=z.copy()
    v=z.copy();p=z.copy()
    out=[];peak=0
    for now in x.swapaxes(0,1):
        # Merged dt*u avoids a large unnormalized current.
        drive=check(check(now-mul(lin,p))-mul(dt,v))
        v=check(mul(retain,v)+mul(lag,p))
        p=now
        assert np.max(abs(z))<.001*L*Q
        k=check(a+mul(z,check(b+mul(z,check(c+mul(z,d))))))
        risk=mul(z,check(e+mul(z,check(f+mul(z,g)))))
        t=check(check(-mul(k,z)-risk)+h)
        z=check(check(z+mul(dt,t))+drive)
        h=check(h+mul(slow,check(risk-h)))
        peak=max(peak,np.max(abs(z)),np.max(abs(h)),np.max(abs(v)),np.max(abs(drive)))
        out.append(z)
    return np.stack(out,1),peak/Q


def decode(h,L,ratio,v,sigma,mean,mode):
    if mode=='q24':
        a,p=fixed_cell(encode(h),L)
        b,q=fixed_cell(mul(a,encode(ratio)),L)
        z=mul(b[:,-1],encode(ratio))
        r=encode(mean/sigma)
        weights=encode(v)
        for j in range(len(v)):
            r=check(r+mul(z[:,j,None],weights[j]))
        return r/Q*sigma,max(p,q,np.max(abs(r))/Q)
    if mode in ('f32','center'):
        m=1 if mode=='center' else L
        a=float_cell((h/m).astype('f'),L,mode=='center')
        b=float_cell(a*ratio.astype('f'),L,mode=='center')
        z=(b[:,-1]*ratio.astype('f'))@v.astype('f')*np.float32(m*sigma)+mean.astype('f')
        assert z.dtype==np.float32
        return z,max(np.max(abs(a)),np.max(abs(b)))
    m=1 if mode=='wire' else L
    a=encode(m*apply(h/L,'filter'))/Q
    b=encode(m*apply(a/m*ratio,'filter'))/Q
    return (b[:,-1]*ratio)@v*(L*sigma/m)+mean,max(np.max(abs(a)),np.max(abs(b)))


def run(root,task,folder):
    seed,y,ref,mean,h,ratio,sigma,v,times,margin=sequences(root,task,folder)
    rows=[]
    for mode in ('wire','scaled','f32','center','q24'):
        for power in range(13 if mode in ('q24','center') else 2,20):
            L=2**power
            pred,peak=decode(h,L,ratio,v,sigma,mean,mode)
            delta=np.linalg.norm(pred-ref,axis=1)
            changed=pred.argmax(1)!=ref.argmax(1)
            rows.append(dict(task=task,seed=seed,mode=mode,L=L,n=len(pred),peak=peak,max_l2=delta.max(),
                             mean_l2=delta.mean(),changed=changed.sum(),
                             correct=(pred.argmax(1)==y.argmax(1)).sum()))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('tasks',nargs='+',choices=('av','har','digits'))
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    for task in args.tasks:
        rows=run(args.root,task,args.out)
        save(args.out/(task+'_precision.csv'),rows)
        for m in ('wire','scaled','f32','center','q24'):
            vals=[r for r in rows if r['mode']==m]
            print(task,m,min(vals,key=lambda x:x['max_l2']),vals[-1]['changed'],flush=True)
