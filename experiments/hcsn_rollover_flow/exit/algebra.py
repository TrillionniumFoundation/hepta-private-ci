"""Sparse bivariate polynomial operations shared by search and verification."""
def scale(s,p):return {i:v*s for i,v in p.items()}
def add(*args):
    d={}
    for f in args:
        for k,v in f.items():
            d[k]=d.get(k,0)+v
    return d

def prod(f,g):
    d={}
    for (i,j),x in f.items():
        for (k,l),y in g.items():
            key=i+k,j+l
            d[key]=d.get(key,0)+x*y
    return d

def grad(f,axis):
    out={}
    for (i,j),v in f.items():
        if axis==0 and i:out[i-1,j]=v*i
        if axis==1 and j:out[i,j-1]=v*j
    return out

def power(f,k):
    p={(0,0):1.}
    for _ in range(k):p=prod(p,f)
    return p
