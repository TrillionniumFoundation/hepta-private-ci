"""Generate sparse multi-round separating cuts. Floating proposals require exact replay."""
from access import *
from cuts import Matrix,dual
from ball import Ball,WEIGHT,root,C,D

def relax(B,ids,depth=8,track=None):
    q=Matrix(B,list(ids))
    center=np.zeros(196)
    radius=R
    aa=[]
    rhs=[]
    stages=[]
    for i in range(depth):
        a,b=q.support(center,radius)
        aa.append(a)
        rhs.append(b+a@center)
        graph=np.vstack(aa)
        target=np.concatenate(rhs)
        value,x,coeffs=dual(graph,target)
        if value<=0:return None
        factor=value/np.linalg.norm(x)
        center=x*factor
        if track is not None:track.append(center)
        stages.append([[int(j),int(round(y*factor*WEIGHT))] for j,y in coeffs if y*factor*WEIGHT>=.5])
        if value>R+1.e-7:
            return stages
        rr=R*R-value*value
        if rr>radius*radius-1.e-7:return None
        radius=np.sqrt(max(0.,rr))
    return None

def confirm(tasks,stages):
    z=Ball(tasks)
    n=len(z.rows)
    needed=[set() for _ in stages]
    for j,ws in enumerate(stages):
        for i,v in ws:
            assert type(i) is int and type(v) is int and v>0 and 0<=i<(j+1)*n
            needed[i//n].add(i%n)
    past={}
    for k,ws in enumerate(stages):
        for i in needed[k]:
            a,b,d=z.one(i)
            rhs=b+int(np.sum(a*z.center))*(z.scale//D)
            past[k*n+i]=(a,rhs,d)
        t=max(past[i][2] for i,v in ws)
        v=np.zeros(z.center.shape,dtype=object)
        rhs=0
        for i,w in ws:
            a,b,d=past[i]
            v+=a*((t//d)*w)
            rhs+=b*((t//d)*w)
        unit=C*t*WEIGHT
        rr=F(25,64)+F(int(np.sum(v*v)),unit*unit)-F(2*rhs,z.scale*unit)
        if rr<0:return rr
        z.center=(v*D)//unit
        z.r=root(rr)+14
    return None

