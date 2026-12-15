"""Witness validation independent of the quadtree and the lattice."""
from common import *
from decimal import Decimal as D,Context,ROUND_FLOOR
from fractions import Fraction as Q
import hashlib
import json

EX=Context(prec=1800)
NEAR=Context(prec=48)
DN=Context(prec=48,rounding=ROUND_FLOOR)

def check_action(z,h,co,x,y,r,act):
    # Directed Decimal lower bounds on the two strict inequalities defining this winner.
    low=[];high=[]
    for zz,(a,b) in zip(z,h):
        t=EX.add(D.from_float(float(zz)),EX.add(EX.multiply(D(float(x)),D(float(a))),EX.multiply(D(float(y)),D(float(b)))))
        span=EX.multiply(D(float(r)),EX.add(D(abs(float(a))),D(abs(float(b)))))
        low.append(NEAR.next_minus(NEAR.exp(EX.subtract(t,span))))
        high.append(NEAR.next_plus(NEAR.exp(EX.add(t,span))))
    for j,sgn in {0:[(0,-1),(1,-1)],1:[(0,1),(2,1)],-1:[(1,1),(2,-1)]}[act]:
        t=D(0)
        for a,l,u in zip(co[j],low,high):
            p=DN.divide(D(sgn*a.numerator),D(a.denominator))
            t=DN.add(t,DN.multiply(p,l if p>0 else u))
        if t<=0:return False
    return True

def valid_box(c,d,h,xy,r,path):
    # Need only cover the reachable budget on every observed state.
    idx=d['Y_ix']
    for i,s in enumerate(idx):
        if s<120:continue
        p=s-120
        b=2-int(np.abs(path[p-p%4:p]).sum())
        if not b:
            assert path[p]==0
            continue
        if not check_action(c.a.z0[i],h[i],criterion(d,i,b),*xy,r,int(path[p])):return False
    return True

def exact_score(pay,path):
    assert len(path)==120 and len(pay)==120 and np.max(np.abs(path.reshape(-1,4)).sum(1))<=2
    def rec(cash):
        u=Q(0)
        for v in reversed(cash):
            u=max(Q(-4),min(Q(4),v+Q(15,16)*u))
        return u
    def ok(t):return int(t[0]>0 and t[1]>0)
    rows=[]
    for lag in (0,1,2):
        for fee in (Q(0),Q(1,10),Q(1,4),Q(1,2)):
            day=[];hour=[]
            for h in range(3):
                sl=slice(40*h,40*(h+1))
                values=[int(a)*Q(float(u))-Q(float(v))-fee if a else Q(0) for a,(u,v) in zip(path[sl],pay[sl,lag])]
                f=sum(values)
                day.append((f,rec(values)))
                hour.append((f,sum(rec(values[k:k+4]) for k in range(0,40,4))))
            def criteria(panel):
                t=tuple(map(sum,zip(*panel)))
                leave=[(t[0]-i,t[1]-j) for i,j in panel]
                return [ok(t),ok(t)*int(all(ok(p) for p in leave)),float(t[0]),float(t[1])]
            rows.append([criteria(hour),criteria(day)])
    t=np.array(rows)
    return dict(hour=t[:,0,:2].sum(0).astype(int).tolist(),day=t[:,1,:2].sum(0).astype(int).tolist(),
                worst_cash_hour_day=[float(t[:,0,2].min()),float(t[:,0,3].min()),float(t[:,1,3].min())],
                active=int(np.abs(path).sum()),days=int(np.any(path.reshape(3,40),axis=1).sum()))

def evaluate(c,d,h,xy,r):
    a=c.a
    # Scratch branch replacement. The pinned source neural graph remains unchanged.
    k,w=next((k,w) for name,k,w in compile_edits(c) if name=='linear_prior')
    rows=np.asarray(w,dtype='<f4')
    rows[:,-1]=xy
    assert np.array_equal(rows[:,-1],xy)
    patch=bytearray(rows.nbytes)
    prior=hashlib.sha256(patch).hexdigest()
    try:
        patch[:]=rows.tobytes()
        read=np.frombuffer(patch,'<f4').reshape(2,770).astype(float)
        hid=np.stack([gelu(a.Z@r[:-2]+r[-2]) for r in read],-1)
        assert np.array_equal(hid,h)
        z=a.z0+hid@read[:,-1]
        score=a.w+a.l-a.p
        score[k]=xy
        H=a.Hcur.copy()
        H[:,:,k]=hid
        np.testing.assert_allclose(H@score+a.bias,z,atol=2e-12,rtol=0)
        stamp=hashlib.sha256(patch).hexdigest()
    finally:
        patch[:]=bytes(len(patch))
        assert hashlib.sha256(patch).hexdigest()==prior
    # Exact ranking at the dyadic centre against the F64 source constants.
    for i in range(len(z)):
        exact=[Q(float(v))+Q(float(xy[0]))*Q(float(u))+Q(float(xy[1]))*Q(float(w)) for v,(u,w) in zip(a.z0[i],h[i])]
        assert exact.index(max(exact))==int(z[i].argmax())
    path=score_actions(d,z[None])[0,30:].ravel()
    panel=law.panel({**d,'Y_z':z},'Y')
    assert np.array_equal(path,np.concatenate([law.decide(panel,np.arange(j,j+40),None,'v8') for j in range(120,360,40)]))
    assert valid_box(c,d,h,xy,r,path)
    before=z.argmax(1)!=a.z0.argmax(1)
    lost=before&(a.z0.argmax(1)==a.y)
    C=exact_score(d['Y_pay'][120:240],path[:120])
    F=exact_score(d['Y_pay'][240:],path[120:])
    assert C['hour'][0]==F['hour'][0]==12
    result=control(d,z)
    for p,v in [('C',C),('F',F)]:
        assert v['day']==[result[p]['passes'],result[p]['delete_one_pass']]
        np.testing.assert_allclose(v['worst_cash_hour_day'],np.array(result[p]['minima'])[[0,3,1]],atol=1e-10,rtol=0)
    return dict(xy=xy,radius=r,sha=stamp,old_lost=int(lost.sum()),all_changes=int(before.sum()),
                test=quality(a,z,c.tst),C=C,F=F)

def run(path):
    c,d,h=load(path)
    goals={
        'even':([-2.,-2.],2**-12),
        'classification':([1/32,-31/32],2**-14),
        'lost':([-63/16,-47/16],2**-15),
        'changes':([-143/1024,-843/1024],2**-17),
        'pair':([-413/16384,-12899/16384],2**-24),
        'C_even':([-2034/1024,-2034/1024],2**-22),
    }
    result={}
    for name,(xy,r) in goals.items():
        print(name,flush=True,file=sys.stderr)
        result[name]=evaluate(c,d,h,xy,r)
    assert result['lost']['old_lost']==6 and result['lost']['test']['lost']==4
    assert result['changes']['all_changes']==306
    assert .69415<result['pair']['test']['pair']<.69417
    return result

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print(json.dumps(run(Path(sys.argv[1])),indent=1,allow_nan=False))
