"""Outward-rounded empirical CE bounds. Only fit labels are used."""
from second_fit import probs
from second_eval import NEW,SEAL
from fit import *
from fractions import Fraction as F
from decimal import Decimal as D, localcontext, ROUND_CEILING, ROUND_FLOOR
M=1<<46
LAM=F(1,10000)

def counts(p,y):
    n=len(y)
    a=np.floor(p*M).astype('int64')
    a[np.arange(n),p.argmax(1)]+=M-a.sum(1)
    balance=a.sum(0)-M*np.bincount(y,minlength=10)
    assert not balance.sum() and a.min()>=0
    before=a.copy()
    for i in range(10):
        while balance[i]>0:
            j=int(np.argmin(balance))
            k=int(np.argmax(a[:,i]))
            s=min(balance[i],-balance[j],a[k,i])
            assert i!=j and s>0
            a[k,i]-=s
            a[k,j]+=s
            balance[i]-=s
            balance[j]+=s
    assert a.min()>=0 and (a.sum(1)==M).all()
    assert (a.sum(0)==M*np.bincount(y,minlength=10)).all()
    return a,int(abs(before-a).sum()//2)

def binary(a):
    z=[[float(w).as_integer_ratio() for w in row] for row in a]
    d=max(b for row in z for v,b in row)
    assert d&(d-1)==0
    return [[v*(d//b) for v,b in row] for row in z],d

def dval(f):
    return D(f.numerator)/D(f.denominator)

def primal(X,xd,y,U,upper):
    V,vd=binary(U)
    rows=list(zip(*V))
    reg=LAM*F(sum(z*z for row in V[:-1] for z in row),2*vd*vd)
    with localcontext() as c:
        c.prec=40
        c.rounding=ROUND_CEILING if upper else ROUND_FLOOR
        out=D.next_plus if upper else D.next_minus
        S=D(0)
        den=D(xd*vd)
        for x,j in zip(X,y,strict=True):
            v=[sum(a*b for a,b in zip(x,w)) for w in rows]
            h=sum(out((D(z-v[j])/den).exp()) for z in v)
            S+=out(h.ln())
        return S/D(len(y))+dval(reg)

def bound(X,xd,y,counts):
    n=len(X)
    cols=list(zip(*X))
    assert all(v==xd for v in cols[-1])
    A=counts.copy()
    A[np.arange(n),y]-=M
    assert (A.sum(0)==0).all()
    rows=list(zip(*A.tolist()))
    sq=sum(sum(x*a for x,a in zip(col,row))**2 for col in cols[:-1] for row in rows)
    penalty=F(sq,(n*M*xd)**2)/(2*LAM)
    with localcontext() as c:
        c.prec=40
        c.rounding=ROUND_CEILING
        # sum q log q is nonpositive. Round this and the penalty up before exact negation.
        S=D(0)
        for v in counts.ravel():
            if v>0:
                # ln(v/M) = ln(v) - ln(M). Round in opposite directions.
                hi=D(int(v)).ln().next_plus()-D(M).ln().next_minus()
                S+=hi*D(int(v))
        return (S/D(n*M)+dval(penalty)).copy_negate()

def main(root):
    assert __debug__
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(42731)
    first=json.loads(data(Path('first/train.json'),SEAL))
    new=json.loads(data(root/'train.json',NEW))
    data(Path('second_fit.py'),new['code'])
    data(Path('fit.py'),new['fit'])
    y,f=read('fit')
    report=dict(code=sha(Path(__file__).read_bytes()),first=SEAL,second=NEW,precision=40,denominator=M,
        lambda_fraction=str(LAM),runs={})
    for i,z in enumerate(f):
        old=parent(i)
        x,mu,sd=norm(z[:,:8])
        X,xd=binary(x)
        tag=str(i)+'_newton'
        w=data(root/(tag+'.f64'),new['arms'][tag]['normalized'])
        U=np.frombuffer(w,'<f8').reshape(9,10)
        assert sha(install(old,U,mu,sd))==new['arms'][tag]['digest']
        # The first run did not store standardized U. Recreate Adam and match the full folded payload.
        (name,V,t),=variants(x,y,True)
        assert name=='adam4096'
        key=str(i)+'_ce_adam4096'
        assert sha(install(old,V,mu,sd))==first['arms'][key]['digest']
        q,moved=counts(probs(x@U),y)
        start=T()
        lo=bound(X,xd,y,q)
        r=dict(dual_lower=str(lo),flow_units=moved,dual=sha(q.astype('<i8').tobytes()),zeros=int((q==0).sum()))
        for alg,W in [('newton',U),('adam',V)]:
            a=primal(X,xd,y,W,False)
            b=primal(X,xd,y,W,True)
            assert lo<=a<=b and b-a<D('1E-29')
            with localcontext() as c:
                c.prec=45
                c.rounding=ROUND_CEILING
                r[alg]=dict(primal_lower=str(a),primal_upper=str(b),gap_upper=str(b-lo),
                    normalized=sha(W.astype('<f8').tobytes()))
        r['certificate_cpu_ms']=(T()-start)/1.e6
        report['runs'][str(i)]=r
        print(i,r['dual_lower'],r['newton']['gap_upper'],r['adam']['gap_upper'],flush=True)
    print(dump(root/'bounds.json',report))
if __name__=='__main__':main(Path(sys.argv[1]))
