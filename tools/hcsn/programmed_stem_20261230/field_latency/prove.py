"""Independent 60-digit matrix exponential and concrete ordering / timing witnesses."""
from flow import *
from decimal import Decimal as N,localcontext
import tempfile
from hia_theta import ThetaMemory,Q
def product(A,B):return [[sum(x*y for x,y in zip(row,col)) for col in zip(*B)] for row in A]
def plus(A,B):return [[x+y for x,y in zip(a,b)] for a,b in zip(A,B)]
def scale(A,z):return [[x*z for x in row] for row in A]
def independent(a,b,c,t):
    # For the chain x'= -a x, y'=x-b y, z'=y-c z the (3,1) entry is the desired convolution.
    with localcontext() as ctx:
        ctx.prec=60
        a,b,c,t=map(lambda z:N(float(z)),[a,b,c,t])
        gen=[[-a,N(0),N(0)],[N(1),-b,N(0)],[N(0),N(1),-c]]
        squarings=max(0,math.ceil(math.log2(max(1.,float(t*(1+max(a,b,c))*8)))))
        g=scale(gen,t/(2**squarings))
        inc=total=[[N(i==j) for j in range(3)] for i in range(3)]
        for k in range(1,40):
            inc=scale(product(g,inc),N(1)/k)
            total=plus(inc,total)
        for _ in range(squarings):total=product(total,total)
        return float(total[1][0]),float(total[2][0])
def poles():
    lam=coefficients(np.array([-1.,1.]))[0]
    vals=[(a,R,s) for a in lam for s in RATES]+[(R,R,R),(R,R+1e-14,R-1e-14),(R,R,1.),(1.,R,R)]
    worst=[0.,0.]
    size=0
    for params in vals:
        for dt in (0.,1e-6,.35,3.,20.):
            F,H=independent(*params,dt)
            x,y=pair(*params[:2],dt),triple(*params,dt)
            worst=[max(worst[0],float(abs(x-F))),max(worst[1],float(abs(y-H)))]
            size+=1
    assert max(worst)<1e-12
    return dict(cases=size,pair_abs=worst[0],triple_abs=worst[1])
def substeps():
    cases=[([0,255],[.35,.35]),([1,3,7],[.25,.17,.82]),([5,5,0,9],[.1,.6,.8,.2])]
    out=[]
    for m,t in cases:
        one=run(m,t,audit=True)
        increments=error(one,run(m,t,(.125,.375,.50),True))
        assert max(increments[:3])<1e-12
        convergence=[]
        for n in (1,2,4,8,16,32,64,128):
            state=run(m,t,(1/n,)*n)
            theta=visible(state)
            gap=float(abs(theta[2]-theta[3]).max())
            convergence.append(gap)
            assert gap<=.9375*max(t)/n+2e-12
        assert convergence[-1]<convergence[0]
        out.append(dict(masks=m,times=t,split_error=increments.tolist(),right_error=convergence))
    return out
def examples():
    V=lambda m,t:visible(run(m,t,audit=True))[:,0]
    order=V([0,1],[.35,.35])
    flip=V([1,0],[.35,.35])
    shift=V([0,1],[.50,.20])
    same1=V([1,1],[.35,.35])
    same2=V([1,1],[.50,.20])
    assert abs((order-flip)[1])>1e-3 and abs((order-shift)[1])>1e-3
    assert max(abs(same1-same2)[:3])<1e-14 and abs((same1-same2)[3])>1e-5
    # Any duration-only shift preserving total time must stay in the same quotient on a constant drive.
    same3=V([1],[.70])
    assert max(abs(same3-same1)[:3])<1e-14
    d=RATES
    x=V([1],[.35])[0]
    y=same3[0]
    formula=float(MASS@(np.exp(-d*.35)*-np.expm1(-d*.35)*(x-y)))
    assert abs(formula-same1[3]+same3[3])<1e-14
    return dict(original=order.tolist(),swapped=flip.tolist(),shifted=shift.tolist(),
                same1=same1.tolist(),same2=same2.tolist(),coalesced=same3.tolist(),
                predicted_right_error=formula)
def derivative():
    settings=[([1,1,3],[.2,.5,.35]),([0,5,6,12],[.35,.20,.4,.6]),([12,11],[.08,.75])]
    error_max=0.
    for masks,times in settings:
        J=jacobian(masks,times)
        for i in range(len(times)-1):
            u,v=np.asarray(times),np.asarray(times)
            u[i]+=1e-5
            u[i+1]-=1e-5
            v[i]-=1e-5
            v[i+1]+=1e-5
            ref=(run(masks,u)[1]-run(masks,v)[1])/2e-5
            error_max=max(error_max,float(max(abs(ref-J[:,i]))))
            assert (np.linalg.norm(J[:,i])>0)==(masks[i]!=masks[i+1])
    assert error_max<1e-9
    return error_max
def fixed(root):
    os.environ['HEPTA_REPO_ROOT']=str(root)
    tempfile.tempdir=str(D)
    stats=[]
    target=.7
    direct=float(MASS@(-np.expm1(-.7*RATES)*target))
    prev=None
    for n in [1,2,4,16,64]:
        x=ThetaMemory(backend='hia')
        for _ in range(n):y=float(x.step(np.array([target]),.7/n)[0])
        code=int(np.rint(Q*y))
        assert abs(y-direct)<x.error_bound+1e-12
        if prev is None:prev=x._state.copy()
        stats.append(dict(steps=n,Q24=code,calls=x.native_calls,modes_changed=int((x._state!=prev).sum()),
                          error=abs(y-direct),bound=x.error_bound))
    assert len({s['Q24'] for s in stats})>1
    return stats
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    out=dict(exponential=poles(),cuts=substeps(),witness=examples(),derivative=derivative(),quantized=fixed(Path(sys.argv[1]).resolve()))
    print(pack(out).decode())
