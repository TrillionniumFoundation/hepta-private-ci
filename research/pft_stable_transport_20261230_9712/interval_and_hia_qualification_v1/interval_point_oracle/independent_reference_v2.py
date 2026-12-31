"""Synthetic exact vector-norm oracle, independent of Gram evaluation."""
from fractions import Fraction as F

COUNTS = dict(vector_norm_evaluations=0, vector_inner_products=0,
              local_quadratic_derivatives=0, point_oracles=0)


def inner(a, b):
    COUNTS['vector_inner_products'] += 1
    return sum((x*y for x,y in zip(a,b)), F(0))


def gram(vectors):
    return tuple(tuple(inner(a,b) for b in vectors) for a in vectors)


def lines_for(vectors, w, lines):
    a0,a1,v = vectors
    g = inner(v,v)
    return ((F(0),F(0)),) + tuple(lines) + ((-w*inner(a0,v)/g, -w*inner(a1,v)/g),)


def column_value(vectors, w, lines, u):
    a0,a1,v = vectors
    full = lines_for(vectors,w,lines)
    k = max(alpha+beta*u for alpha,beta in full)
    residual = tuple(w*(a+u*b)+vv*k for a,b,vv in zip(a0,a1,v))
    COUNTS['vector_norm_evaluations'] += 1
    return inner(residual,residual)


def quadratic_derivative(vectors, w, lines, u, side):
    full = lines_for(vectors,w,lines)
    knots = {F(0),F(1)}
    for i,(a,b) in enumerate(full):
        for aa,bb in full[i+1:]:
            if b != bb:
                k = (aa-a)/(b-bb)
                if 0 < k < 1: knots.add(k)
    available = [abs(k-u) for k in knots if (k-u)*side>0]
    step = min(available)/4
    e0 = column_value(vectors,w,lines,u)
    e1 = column_value(vectors,w,lines,u+side*step)
    e2 = column_value(vectors,w,lines,u+side*2*step)
    COUNTS['local_quadratic_derivatives'] += 1
    return side*(-3*e0+4*e1-e2)/(2*step)


def point(vectors, columns, u):
    COUNTS['point_oracles'] += 1
    a0,a1,v = vectors
    aa = tuple(a+u*b for a,b in zip(a0,a1))
    q,d,aq = inner(aa,aa),inner(aa,v),inner(aa,a1)
    out=[]
    for j,w,lines in columns:
        full=lines_for(vectors,w,lines)
        values=tuple(alpha+beta*u for alpha,beta in full)
        k=max(values)
        active=[beta for (_,beta),z in zip(full,values) if z==k]
        residual=tuple(w*x+vv*k for x,vv in zip(aa,v))
        energy=column_value(vectors,w,lines,u)
        base=2*inner(residual,tuple(w*x for x in a1))
        multiplier=2*inner(residual,v)
        left=quadratic_derivative(vectors,w,lines,u,-1)
        right=None if u==1 else quadratic_derivative(vectors,w,lines,u,1)
        out.append(dict(index=j,q=q,d=d,aq=aq,kappa=k,line_values=values,
                        slope_left=min(active),slope_right=max(active),
                        energy=energy,base=base,multiplier=multiplier,left=left,right=right))
    c=sum((w*w for _,w,_ in columns),F(0))
    head=c*(1/u-1)**2
    hd=2*c*(u-1)/u**3
    return dict(columns=out,energy=sum((z['energy'] for z in out),head),
                left=sum((z['left'] for z in out),hd),
                right=None if u==1 else sum((z['right'] for z in out),hd))


def restricted_quadratic_min(c, r, constant, lo, hi):
    x=max(lo,min(hi,r))
    return c*(x-r)**2+constant

