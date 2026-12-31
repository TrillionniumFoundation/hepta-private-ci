"""Compile age-aware Markov weights. All arguments are integers or exact fractions."""
from pathlib import Path
import struct,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rational import F,S,add,sub,mul,phi,prob,exponential,must,up,counts,lru_cache
Q=1<<48
R=F(4)
A=F(17,20)
H=F(1,5)
VAR=F(16,25)
END=F(6,5)
ONE=(S,S)
ZERO=(0,0)

@lru_cache(maxsize=None)
def first(d,t,u):
    if t<=0:return ZERO
    if not d:return ONE
    must(0<d<=9 and 0<t<=END,'first passage domain')
    z=phi(-d-u*t,VAR*t)
    return prob(add(z,mul(exponential(-2*u*d/VAR),phi(-d+u*t,VAR*t))))

@lru_cache(maxsize=None)
def count(d,t,u):
    val=ZERO
    while t>0:
        val=add(val,first(d,t,u))
        d+=A;t-=H
    return val

def grid(L):
    size=8*L
    x=sorted(set([(2*j+1)*R/(2*size) for j in range(size)]+[F(1,4),F(9,20),A,F(5,4)]))
    edges=[F(0)]+[(a+b)/2 for a,b in zip(x,x[1:])]+[R]
    must(len(x)==size+4 and len(edges)==len(x)+1,'nodes')
    return x,edges

def compile_grid(u,L):
    x,bounds=grid(L)
    n=len(x);dt=H/L;size=n+L+1
    mass=[];reward=[];rows=[];epsilon=er=0
    for i,d in enumerate(x):
        g=exponential(-2*u*d/VAR)
        # Survivor cumulative primitive evaluated on the actual rational edges.
        c=[sub(phi(y-d-u*dt,VAR*dt),mul(g,phi(y+d-u*dt,VAR*dt))) for y in bounds]
        z=[prob(sub(b,a)) for a,b in zip(c,c[1:])]
        z.append(first(d,dt,u))
        tail=prob(sub(sub(ONE,g),c[-1]))
        must(sum(v[0] for v in z)+tail[0]<=S<=sum(v[1] for v in z)+tail[1],'interval row')
        a=[v[0]*Q//S for v in z]
        pad=Q-sum(a)
        must(pad>=0 and pad*S>=Q*tail[0],'negative tail')
        diff=sum(v[1]-j*(S//Q) for j,v in zip(a,z,strict=True))
        epsilon=max(epsilon,2*diff)
        er=max(er,z[-1][1]-a[-1]*(S//Q))
        mass.append(a+[0]*(L-1)+[pad])
        reward.append(a[-1])
        rows.append(z+[tail])
    for j in range(L):
        dest=n+j+1 if j<L-1 else x.index(A)
        mass.append([Q*int(c==dest) for c in range(size)])
        reward.append(0)
    mass.append([0]*(size-1)+[Q]);reward.append(0)
    must(len(mass)==len(reward)==size and all(len(r)==size and min(r)>=0 and sum(r)==Q for r in mass),'stored mass')
    must(all(mass[j][n]==reward[j] for j in range(size)),'event')
    return mass,reward,rows,epsilon,er

def initial(L):
    x,_=grid(L)
    n=len(x)
    pure=[0]*(n+L+1);pure[x.index(F(9,20))]=4
    mix=[0]*(n+L+1)
    mix[x.index(F(1,4))]=2;mix[x.index(F(5,4))]=1
    mix[n+L//2]=1
    return pure,mix

def unpack(points,L):
    x,_=grid(L)
    m=len(x)+L+1
    must(len(points)==8*m*(m+1),'field width')
    data=struct.unpack('<'+'Q'*(m*m+m),points)
    return [list(data[j*m:(j+1)*m]) for j in range(m)],list(data[m*m:])
def pack(matrix,reward):
    values=sum(matrix,[])+reward
    return struct.pack('<'+'Q'*len(values),*values)

def references(u,L):
    x,bounds=grid(L)
    dt=H/L
    ref=[];limits=[]
    for k in range(6*L+1):
        t=dt*k
        # Exact renewal identity on the whole, non-truncated state space.
        v=[count(d,t,u) for d in x]+[count(A,t-H+dt*j,u) for j in range(L)]+[ZERO]
        ref.append(v)
        bound=[]
        for i,d in enumerate(x):
            left=count(bounds[i],t,u)
            right=count(bounds[i+1],t,u)
            bound.append(max(0,left[1]-v[i][0],v[i][1]-right[0]))
        bound.append(max(0,count(A,t-H+dt,u)[1]-count(A,t-H,u)[0]))
        limits.append(bound)
    return ref,limits

def interval_dot_scaled(w,y):
    return sum(a*z[0] for a,z in zip(w,y,strict=True)),sum(a*z[1] for a,z in zip(w,y,strict=True))
def exact_dot(x,y):
    return sum(a*b for a,b in zip(x,y,strict=True))

def certificates(u,L,bundle,tables):
    p,r,rows,ep,er=bundle
    ref,limits=tables
    m=len(p)
    tail=count(R,END,u)[1]
    upper=[0]*m
    cells=0
    results=[]
    for n in range(1,6*L+1):
        local=limits[n-1]
        # All finite cells only. The last item is R0. No repeated age-row or tail charge.
        cells+=max(up(sum(v[1]*w for v,w in zip(row[:-1],local,strict=True)),S) for row in rows)
        new=[]
        for j in range(m):
            lower,higher=interval_dot_scaled(p[j],ref[n-1])
            low=ref[n][j][0]*Q-r[j]*S-higher
            high=ref[n][j][1]*Q-r[j]*S-lower
            new.append(up(max(abs(low),abs(high))+exact_dot(p[j],upper),Q))
        upper=new
        fields=n*er+n*(n-1)//2*ep
        results.append(dict(defect=upper,cells=cells,tail=tail,storage=fields))
    return results

def sources(u,L,identifier,n):
    # Evaluate the initial distributions independently of node ordering.
    t=n*H/L
    if identifier==0:return count(F(9,20),t,u)
    a=count(F(1,4),t,u);b=count(F(5,4),t,u);c=count(A,t-F(1,10),u)
    return tuple(2*a[i]+b[i]+c[i] for i in (0,1))
