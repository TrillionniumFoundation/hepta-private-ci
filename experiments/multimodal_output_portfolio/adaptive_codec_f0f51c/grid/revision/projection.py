"""Exact projection of a four-cell target onto the hull of static returns."""

from fractions import Fraction as F


def dot(p,x,y):
    return sum((w*u*v for w,u,v in zip(p,x,y,strict=True)),F())


def minus(x,y):
    return tuple(u-v for u,v in zip(x,y,strict=True))


def solve(a,r):
    aug=[list(row)+[value] for row,value in zip(a,r,strict=True)]
    for k in range(len(aug)):
        # Every basis used is affinely independent. The weighted Gram is SPD.
        if aug[k][k]<=0:
            raise ArithmeticError("nonpositive pivot")
        aug[k]=[x/aug[k][k] for x in aug[k]]
        for j,row in enumerate(aug):
            if k!=j:
                aug[j]=list(minus(row,[row[k]*v for v in aug[k]]))
    return [row[-1] for row in aug]


def affine(p,points,keys):
    x=points[keys[0]]
    others=[minus(points[j],x) for j in keys[1:]]
    gram=[[dot(p,i,j) for i in others] for j in others]
    coeff=solve(gram,[-dot(p,x,j) for j in others])
    return dict(zip(keys,[1-sum(coeff,F()),*coeff],strict=True))


def combine(points,weights):
    return tuple(sum((w*points[j][i] for j,w in weights.items()),F()) for i in range(4))


def optimize(p,utilities):
    if len(p)!=4 or sum(p)!=1 or min(p)<=0 or not utilities:
        raise ValueError("positive law")
    for col in utilities.values():
        if len(col)!=4 or min(col)<-F(1,10) or max(col)>F(1,4):
            raise ValueError("four cell means")
    points={j:tuple(v-F(1,2) for v in q) for j,q in utilities.items()}
    weights={min(points,key=lambda k:dot(p,points[k],points[k])):F(1)}
    transitions=0
    prior=None
    for turn in range(10000):
        x=combine(points,weights)
        sq=dot(p,x,x)
        if prior is not None and sq>=prior:
            raise ArithmeticError("no strict improvement")
        prior=sq
        support={k:dot(p,x,v)-sq for k,v in points.items()}
        j=min(support,key=support.get)
        if support[j]>=0:
            if (
                sum(weights.values())!=1 or min(weights.values())<=0 or len(weights)>4
                or any(support[k] for k in weights)
            ):
                raise ArithmeticError("projection certificate")
            return weights,support,turn,transitions
        if j in weights:
            raise ArithmeticError("affine optimum")
        weights[j]=F()
        while True:
            transitions+=1
            target=affine(p,points,list(weights))
            if min(target.values())>=0:
                weights={k:t for k,t in target.items() if t}
                break
            gap=min(weights[k]/(weights[k]-t) for k,t in target.items() if t<0)
            if not 0<gap<1:
                raise ArithmeticError("invalid edge")
            weights={k:t for k,w in weights.items() if (t:=(1-gap)*w+gap*target[k])}
    raise ArithmeticError("iteration limit")


def value(p,returns):
    h=sum(w*v*(1-v) for w,v in zip(p,returns,strict=True))
    return h*(1-h)
