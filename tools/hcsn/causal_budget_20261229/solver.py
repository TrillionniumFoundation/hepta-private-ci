"""Real-affine feasibility and stored F32 hard budgets for direct readout updates."""
import math
import numpy as np

from inputs import N,GAMMA,TOL,check,digest
from fields import rank_space,orthogonal,replay,f64,peak

RESERVE2=.25
MARGIN=1e-6
STEP=1.
HEADER_BYTES=256
SLOT=np.dtype([('centre','<f4',(128,)),('left','<f4',(8,)),('radius','<f8')])
check(SLOT.itemsize==552,'record stride')
CAP_BYTES=HEADER_BYTES+160*SLOT.itemsize


def sq(x):
    return float(np.sum(x*x,dtype=np.float64))


def balls(m2,s2,d,r2,step=1.):
    """m2 minimum squared cumulative, s2 nearest squared step. d separation in null space."""
    check(all(math.isfinite(v) and v>=0 for v in (m2,s2,d,r2,step)),'invalid geometry')
    if m2>r2:
        return False,'cumulative',None,None
    if s2>step*step:
        return False,'step',None,None
    a,b=math.sqrt(r2-m2),math.sqrt(step*step-s2)
    return (a+b>=d,'ok' if a+b>=d else 'separation',a,b)


def line_limit(v,bias,r2):
    """Largest t in [0,1] with ||bias+t v||^2 <= r2, given a feasible starting point."""
    if sq(bias+v)<=r2:
        return 1.
    a=sq(v)
    b=float((v*bias).sum())
    c=min(0.,sq(bias)-r2)
    if a==0:
        return 0.
    root=math.sqrt(b*b-a*c)
    t=(-c/(b+root) if b>0 else (root-b)/a)
    return min(max(t,0.),1.)


def scaled(values):
    """Each F32 number is an integer multiple of 2^-149."""
    for bits in np.asarray(values,dtype='<f4').reshape(-1).view('<u4').tolist():
        e=(bits>>23)&255
        if e==255:
            raise ValueError('non-finite F32 word')
        low=bits&8388607
        mag=low if e==0 else (8388608+low)<<(e-1)
        yield -mag if bits>>31 else mag


D2=1<<298
D4=1<<596


def exact_fixed(a,b):
    return sum((x-y)**2 for x,y in zip(scaled(a),scaled(b),strict=True))


def exact_local(centre,left):
    return (D2+sum(v*v for v in scaled(centre)))*sum(v*v for v in scaled(left))


class Fixed:
    def __init__(self,h,w,y,limit2):
        self.h,self.w0,self.w,self.y=h,w,w.copy(),y
        self.limit2=limit2
        self.accept=[]
        self.q=rank_space(h['keep'])
        self.minimal=np.zeros_like(w,dtype=float)
        self.x=f64(h['background'])/math.sqrt(len(h['background']))
        self.want=f64(h['edits'])@f64(w).T+y
        self.anchor=f64(h['keep'])@f64(w).T
        self.norm2=0
        self.trace=[]

    def attempt(self,i):
        h=f64(self.h['edits'][i])
        u=orthogonal(h,self.q)
        size=float(np.linalg.norm(u))
        row=dict(index=i,space=self.w.shape[1]-len(self.q))
        self.trace.append(row)
        if size<=1e-10*np.linalg.norm(h):
            row['status']='span'
            return False
        q=np.vstack((self.q,u/size))
        least=self.minimal+(self.y[i]-self.minimal@h)[:,None]*u/(size*size)
        old=f64(self.w)-self.w0
        projected=(old@q.T)@q
        free=old-projected
        m2,s2,d=sq(least),sq(least-projected),math.sqrt(sq(free))
        ok,reason,a,b=balls(m2,s2,d,self.limit2)
        row.update(required_norm=math.sqrt(m2),required_step=math.sqrt(s2),separation=d,status=reason)
        if a is not None:
            row['gap']=a+b-d
        if not ok:
            return False
        # Leave room for F32 rounding. Report guard-band rejections separately.
        r2=(math.sqrt(self.limit2)-MARGIN)**2
        ok,_,a,b=balls(m2,s2,d,r2,STEP-MARGIN)
        if not ok:
            row['status']='rounding_guard'
            return False
        initial=least+(a/(a+b) if a+b else 0.)*free
        c=self.x-(self.x@q.T)@q
        wish=least-(least@self.x.T)@np.linalg.solve(c@c.T+np.eye(len(c))/GAMMA,c)
        v=wish-initial
        t=min(line_limit(v,initial,r2),line_limit(v,initial-old,(STEP-MARGIN)**2))
        update=initial+t*v
        proposal=(f64(self.w0)+update).astype('f')
        # Compare exact squared norms of stored bytes, not the double-precision design.
        n2=exact_fixed(proposal,self.w0)
        inc2=exact_fixed(proposal,self.w)
        idx=self.accept+[i]
        error=peak(replay(self.h['edits'][idx],proposal)-self.want[idx][None])
        anchor=peak(replay(self.h['keep'],proposal)-self.anchor[None])
        row.update(fraction=t,norm=math.sqrt(n2/D2),step=math.sqrt(inc2/D2),error=error,anchor=anchor)
        if n2>int(self.limit2*4)*(D2//4) or inc2>D2 or max(error,anchor)>TOL:
            row['status']='stored'
            return False
        self.w=proposal
        self.q,self.minimal,self.norm2=q,least,n2
        self.accept.append(i)
        return True


def locality(records,raw):
    """Compact support with a virtual final constant coordinate of one."""
    out=np.zeros((len(raw),8),np.float32)
    active=np.zeros(len(raw),bool)
    z=f64(raw.reshape(len(raw),128))
    for record in records:
        diff=z-record['centre']
        d2=np.sum(diff*diff,axis=1)
        radius=float(record['radius'])
        hit=d2<radius*radius
        check(not (active&hit).any(),'multiple supports')
        active|=hit
        if hit.any():
            weight=(1-d2[hit]/(radius*radius))**2
            dot=(z[hit]*record['centre']).sum(axis=1)+1.
            out[hit]=((weight*dot)[:,None]*record['left']).astype('f')
    return out


def flat(x):
    return x.reshape(len(x),128)


class Slots:
    """Append-only coefficient rows. Only shrink radii already in use."""
    def __init__(self,x,h,head,baseline,y,fixed_ids,capacity,radius):
        self.x=x
        self.cap=capacity
        self.storage=np.zeros(capacity,SLOT)
        self.n2=exact_fixed(head,baseline)*D2
        self.r2=radius**2*D4
        self.accept=[]
        self.trace=[]
        self.excluded=f64(flat(np.concatenate((x['keep'],x['edits'][fixed_ids]))))
        self.want=f64(h['edits'])@f64(baseline).T+y
        self.base=replay(h['edits'],head)

    def attempt(self,i):
        row=dict(index=i)
        self.trace.append(row)
        n=len(self.accept)
        if n>=self.cap:
            row['status']='full'
            return False
        point=self.x['edits'][i].reshape(128)
        z=f64(point)
        factor=1+sq(z)
        distance=np.linalg.norm(f64(self.storage['centre'][:n])-z,axis=1)
        nearest=min(np.linalg.norm(self.excluded-z,axis=1).min(),distance.min(initial=np.inf))
        if nearest<1e-8:
            row['status']='collision'
            return False
        r=min(math.sqrt(factor)/16,.49*nearest)
        left=((self.want[i]-self.base[0,i])/factor).astype('f')
        step2=exact_local(point,left)
        proposed=self.n2+step2
        row.update(proposed=math.sqrt(proposed/D4),step=math.sqrt(step2/D4))
        if step2>D4 or proposed>self.r2:
            row['status']='norm'
            return False
        response=factor*f64(left)
        vals=self.base[:,i]+response
        vals[1:]=self.base[1:,i].astype('f')+response.astype('f')
        err=peak(vals-self.want[i])
        if err>TOL:
            row['status']='stored'
            return False
        self.storage['radius'][:n]=np.minimum(self.storage['radius'][:n],.49*distance)
        self.storage[n]=(point,left,r)
        self.n2=proposed
        self.accept.append(i)
        row.update(status='ok',error=err)
        return True

    def records(self):
        return self.storage[:len(self.accept)]


def solve(method,radius,cap,x,h,w,y):
    check(radius in (1,4) and method in ('fixed','hybrid','local') and 0<=cap<=N,'setup')
    limit2=radius*radius-(RESERVE2 if method=='hybrid' else 0.)
    fixed=Fixed(h,w,y,limit2)
    start=N
    if method!='local':
        for i in range(N):
            before=digest(fixed.w)
            if not fixed.attempt(i):
                check(digest(fixed.w)==before,'failed fixed commit')
                if method=='hybrid':
                    start=i
                    break
    else:
        start=0
    store=Slots(x,h,fixed.w,w,y,fixed.accept,cap,radius)
    for i in range(start,N):
        before=store.storage.tobytes()
        if not store.attempt(i):
            check(store.storage.tobytes()==before,'failed local commit')
    return fixed,store
