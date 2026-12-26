"""Fixed exact algebraic fixtures; no retained data, randomness or neural calls."""
from fractions import Fraction as Q
from qp_problem import Problem
from head_qp_bridge import HeadRequest, RIDGE


def eye(n):
    return tuple(tuple(Q(i==j) for j in range(n)) for i in range(n))


def box(n,radii=None):
    radii=(Q(1),)*n if radii is None else radii
    a=[];b=[]
    for i in range(n):
        row=tuple(Q(i==j) for j in range(n))
        a.extend((row,tuple(-x for x in row)));b.extend((radii[i],radii[i]))
    return tuple(a),tuple(b)


def small():
    out=[]
    for name,g in (("interior1",Q(1,4)),("upper1",Q(3)),("lower1",-Q(3))):
        a,b=box(1,(Q(1,2),))
        out.append(Problem(name,eye(1),(g,),a,b))
    a,b=box(2)
    out.append(Problem("correlated2",((Q(2),Q(1)),(Q(1),Q(2))),(Q(2),Q()),a,b))
    h=((Q(3,2),Q(1)),(Q(1),Q(3,2)))
    out.append(Problem("trust2",h,(Q(1),Q(1)),a+((Q(1),Q(1)),),b+(Q(1,2),)))
    aa,bb=box(2,(Q(1,4),Q(1)))
    out.append(Problem("box_and_trust2",eye(2),(Q(2),Q(1)),
                       aa+((Q(1),Q(1)),),bb+(Q(1,2),)))
    out.append(Problem("zero_gradient2",h,(Q(),Q()),a,b))
    out.append(Problem("blocked_zero2",eye(2),(Q(1),Q()),
                       a,(Q(),Q(1),Q(1),Q(1))))
    out.append(Problem("duplicate2",eye(2),(Q(2),Q(1)),
                       a+((Q(1),Q()),(Q(),Q())),b+(Q(1),Q())))
    out.append(Problem("negative2",h,(-Q(2),-Q(1)),a,b))
    h3=tuple(tuple(Q(1)+(Q(1,1<<20) if i==j else Q()) for j in range(3)) for i in range(3))
    d=(Q(1,4),-Q(1,8),Q(1,16))
    g=tuple(sum((h3[i][j]*d[j] for j in range(3)),Q()) for i in range(3))
    aa,bb=box(3)
    out.append(Problem("near_collinear3",h3,g,aa,bb))
    aa,bb=box(3,(Q(1,4),Q(1,4),Q(1)))
    d=(Q(1,4),-Q(1,4),Q())
    trust=(Q(1),-Q(1),Q(1))
    g=tuple(d[i]+2*trust[i]+(Q(1) if i==0 else Q()) for i in range(3))
    out.append(Problem("mixed_active3",eye(3),g,aa+(trust,),bb+(Q(1,2),)))
    return tuple(out)


def gram(rows):
    return tuple(tuple(sum((row[i]*row[j] for row in rows),Q())/len(rows)
                       +(RIDGE if i==j else Q()) for j in range(9)) for i in range(9))


def witness_problem(name,rows,theta,d,active_values):
    h=gram(rows);a=[];b=[]
    for i in range(9):
        r=Q(2 if i==8 else 1);row=tuple(Q(i==j) for j in range(9))
        a.extend((row,tuple(-x for x in row)));b.extend((r-theta[i],r+theta[i]))
    for row in rows:a.extend((row,tuple(-x for x in row)));b.extend((Q(1,2),Q(1,2)))
    lam=tuple(active_values.get(j,Q()) for j in range(len(a)))
    g=tuple(sum((h[i][j]*d[j] for j in range(9)),Q())+
            sum((lam[k]*a[k][i] for k in range(len(a))),Q()) for i in range(9))
    return Problem(name,h,g,tuple(a),tuple(b)),d,lam


def known_nine():
    ones=(Q(1),)*9;rows=(ones,ones)
    alternating=tuple(Q(1 if i%2==0 else -1,16) if i<8 else Q() for i in range(9))
    out=[witness_problem("rank1_interior9",rows,(Q(),)*9,alternating,{})]
    out.append(witness_problem("rank1_trust9",rows,(Q(),)*9,(Q(1,18),)*9,{18:Q(3)}))
    theta=(Q(3,4),)+(Q(),)*8;d=(Q(1,4),)+(Q(),)*8
    out.append(witness_problem("box9",rows,theta,d,{0:Q(1)}))
    d=(Q(1,4),Q(1,4))+(Q(),)*7
    out.append(witness_problem("box_and_trust9",rows,theta,d,{0:Q(1),18:Q(3)}))
    near=(tuple(Q(1)-(Q(1,1<<20) if i==0 else Q()) for i in range(9)),ones)
    out.append(witness_problem("near_collinear9",near,(Q(),)*9,alternating,{}))
    theta=(Q(1),)*8+(Q(2),)
    out.append(witness_problem("zero_at_boundary9",rows,theta,(Q(),)*9,
                               {2*i:Q(1) for i in range(9)}))
    tiny=Q(1,1<<1074);component=tiny/(Q(9)+RIDGE)
    out.append(witness_problem("nonzero_below_binary64_9",rows,(Q(),)*9,(component,)*9,{}))
    return tuple(out)


def head_request(name,collapsed=False):
    rows=(tuple(float(1).hex() for _ in range(9)),)*4
    theta=float(0.5 if collapsed else 0.0).hex()
    words=tuple((theta,)*42 for _ in range(9))
    if collapsed:
        gradient=tuple((float.fromhex("0x1.0000000000000p-60").hex(),)*42 for _ in range(9))
    else:
        gradient=tuple(tuple(float((j%3-1)/8).hex() for j in range(42)) for _ in range(9))
    return HeadRequest(name,rows,(Q(1,4),)*4,words,gradient)
