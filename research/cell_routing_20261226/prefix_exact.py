"""Integer elimination with a common determinant and exact prefix loss identities."""
from fractions import Fraction as F
import numpy as np

from prefix_update import need,state
from feedback_readout import S,Q


def exact(prior):
    n,A,B=state(prior)
    a=A.astype(object)
    b=B.astype(object)
    eye=np.eye(9,dtype=np.int64).astype(object)
    M=np.column_stack((a,b,eye)).tolist()
    d=1
    for k in range(9):
        p=M[k][k]
        need(p>0,"nonpositive pivot")
        for i in range(9):
            if i==k:
                continue
            factor=M[i][k]
            for j,v in enumerate(M[k]):
                value,rem=divmod(p*M[i][j]-factor*v,d)
                need(not rem,"exact division")
                M[i][j]=value
        d=p
    T=np.array(M,dtype=object)
    U=T[:,9:13]
    V=T[:,13:]
    need((T[:,:9]==d*eye).all() and (a@U==d*b).all() and (a@V==d*eye).all(),"normal equations")
    return d,U,V


def rounded(d,U):
    return ((2*U+d)//(2*d)).astype(np.int64)


def optimum(prior,d,U,constant):
    B=state(prior)[2].astype(object)
    return F(constant*d-int((B*U).sum()),d)


def verify_step(old,new,prior,post,constant,h,y):
    d,U,V=old
    D,W,_=new
    residual=y*d-h@U
    square=int(residual@residual)
    need(d+int(h@V@h)==D,"determinant lemma")
    base=optimum(prior,d,U,constant)
    following=constant+int(y@y)
    inc=F(square,d*D)
    need(base+inc==optimum(post,D,W,following),"objective increment")
    loss=F(square,d*d)
    return following,loss,inc,loss-inc


def loss(w,h,y):
    delta=y-h@w.astype(object)
    return int(delta@delta)


def gap(exact_answer,integer_answer,y):
    # The linear term has a sign and can outweigh the quadratic term.
    d,u=exact_answer
    delta=integer_answer*d-u
    residual=y*d-u
    return F(int(delta@delta)-2*int(residual@delta),d*d)


def value_at(raw,constant,w):
    _,a,b=state(raw)
    return constant+int(((a@w-2*b)*w).sum())


def difference(d,U,prior,w):
    delta=w.astype(object)*d-U
    A=state(prior)[1].astype(object)
    return F(int(((A@delta)*delta).sum()),d*d)


def decimal(x):
    # A fixed integer scale avoids serializing long denominator strings.
    x=F(x)/Q
    return (x.numerator*10**6)//x.denominator
