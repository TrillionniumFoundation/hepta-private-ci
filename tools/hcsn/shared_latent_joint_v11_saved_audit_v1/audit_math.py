"""Saved rational arithmetic only; independent of all candidate modules."""
from fractions import Fraction as F
N = 3


def J(x):
    g = tuple(F(a) for a in x["g"])
    h = tuple(tuple(F(a) for a in r) for r in x["h"])
    if len(g) != N or len(h) != N or any(len(r) != N for r in h):
        raise ValueError("saved jet dimensions")
    if any(h[i][j] != h[j][i] for i in range(N) for j in range(N)):
        raise ValueError("saved asymmetric Hessian")
    return F(x["v"]), g, h


def constant(v):
    z = (F(0),) * N
    return F(v), z, (z,) * N


def add(a, b):
    return (a[0] + b[0], tuple(a[1][i] + b[1][i] for i in range(N)),
            tuple(tuple(a[2][i][j] + b[2][i][j] for j in range(N)) for i in range(N)))


def scale(a, b):
    b = F(b)
    return a[0] * b, tuple(v * b for v in a[1]), tuple(tuple(v * b for v in r) for r in a[2])


def multiply(a, b):
    return (a[0] * b[0], tuple(a[1][i] * b[0] + a[0] * b[1][i] for i in range(N)),
            tuple(tuple(a[2][i][j] * b[0] + a[0] * b[2][i][j]
                         + a[1][i] * b[1][j] + a[1][j] * b[1][i]
                         for j in range(N)) for i in range(N)))


def total(items):
    answer = constant(0)
    for item in items:
        answer = add(answer, item)
    return answer


def quotient(a, b):
    v = a[0] / b[0]
    g = tuple((a[1][i] - v*b[1][i]) / b[0] for i in range(N))
    h = tuple(tuple((a[2][i][j]-v*b[2][i][j]-g[i]*b[1][j]-g[j]*b[1][i])/b[0]
                    for j in range(N)) for i in range(N))
    return v, g, h


def closed_gate(t):
    d = t*t+2
    return (F(1,2)+t/d, ((2-t*t)/d**2,F(0),F(0)),
            ((2*t*(t*t-6)/d**3,F(0),F(0)),(F(0),F(0),F(0)),(F(0),F(0),F(0))))


def pair_bounds(raw):
    triples = [[F(a) for a in row] for row in raw]
    A = [(1+v*v,2*v*g,2*g*g+2*v*h) for v,g,h in triples]
    sums = [sum(a[k] for a in A) for k in range(3)]
    s = triples[0][1]+triples[1][1]
    t = sum(2*a[1]**2+a[2] for a in triples)
    old,new=[],[]
    for i in range(2):
        floor=1/sums[0]
        p1=(A[i][1]+sums[1])/2
        p2=(A[i][2]+sums[2]+2*p1*sums[1])/2
        score=p1/floor
        original={"lower":floor,"value_upper":F(1),"first":p1,"second":p2,
                  "score":score,"log_second":p2/floor+score*score}
        lo=max(floor,1/(2+triples[1-i][0]**2))
        refined={"lower":lo,"value_upper":(1+triples[i][0]**2)/(2+triples[i][0]**2),
                 "first":min(p1,s/4),"second":min(p2,t/4+s*s/10),
                 "score":min(score,(1-lo)*s),
                 "log_second":min(original["log_second"],(1-lo)*t+s*s/4)}
        old.append(original);new.append(refined)
    return old,new


def ndu(mean, variance):
    beta=F(1,8)
    D=1+variance[0]
    value=(mean[0]+beta,-beta)
    gradient=tuple((mean[1][i],-beta*variance[1][i]/(2*D)) for i in range(N))
    hessian=tuple(tuple((mean[2][i][j],-beta*variance[2][i][j]/(2*D)
                         +beta*variance[1][i]*variance[1][j]/(4*D**2))
                        for j in range(N)) for i in range(N))
    return D,value,gradient,hessian


def saved_ndu(r):
    return (F(r["positive_radical_squared"]),tuple(F(a) for a in r["value"]),
            tuple(tuple(F(a) for a in pair) for pair in r["g"]),
            tuple(tuple(tuple(F(a) for a in pair) for pair in row) for row in r["h"]))


def radical_nonnegative(a,b,D):
    if D<=0: raise ValueError("positive radical")
    if b==0: return a>=0
    if a>=0 and b>=0: return True
    if a<=0 and b<=0: return False
    return a*a>=b*b*D if a>=0 else b*b*D>=a*a


def serial(x):
    if isinstance(x,F): return str(x)
    if isinstance(x,(tuple,list)): return [serial(a) for a in x]
    if isinstance(x,dict): return {k:serial(v) for k,v in x.items()}
    return x
