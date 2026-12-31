"""Integer-only probability proof. Input doubles are treated as exact binary rationals.
No random numbers and no runtime loading of observations, responses or trained models.
"""
from pathlib import Path
import ctypes as C
from fractions import Fraction as F
from math import comb,isqrt
import sys,os,subprocess,json,hashlib,time
HERE=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError('checking requires assertions enabled')
Q=1<<60
LAWS=(('static_iid',64,65,0,()),('markov_iid',64,80,1,()),('forced_iid',64,80,0,(48,)),
      ('static_long_shift',128,60,0,()),('markov_high_hazard',64,80,2,()),('double_switch',96,80,0,(32,80)))
NAME=['prior','cubic','damage','repair']
def table():
    q=json.loads((HERE/'r3_affine.json').read_text())
    mats=[]
    for s in (0,2,1):
        m=[[0]*9 for _ in range(9)]
        for i in (0,1):
            for j in (0,1):
                r=i*4+j*2
                a,b,c,d,e=[F(v[j]) for v in q[i][s]]
                assert a+b+c<=1 and d+e<=1 and a+b<=F(971,1000) and d<=F(971,1000)
                assert all(v[0]==v[1] for v in q[i][1])
                assert all(v[0]==w[1] for v,w in zip(q[i][0],q[i][2]))
                assert all(v[1]==w[0] for v,w in zip(q[i][0],q[i][2]))
                m[r][r],m[r][r+1],m[r][8]=a,b,c
                m[r+1][r+1],m[r+1][8]=d,e
        m[8][8]=1
        assert all(v>=0 for row in m for v in row)
        mats.append(m)
    return mats

T=table()
def verify_box():
    # Exact interval over the two fast coordinates (A, U=B+A).
    bounds=(F(151,256),F(209,256),F(249,256),F(263,256))
    def step(box):
        x,y,z,w=box
        A=[];U=[]
        for M in T[:2]:
            for j in (0,2):
                d,g,b=M[j][j],M[j][j+1],M[j][8]
                a,m=M[j+1][j+1],M[j+1][8]
                for v in (x,y):
                    A.append(a*v+m)
                    for u in (z,w):U.append(d*u+(g+a-d)*v+b+m)
        return min(A),max(A),min(U),max(U)
    box=(F(1,2),F(1,2),F(1),F(1))
    for _ in range(16):box=step(box)
    for x,y,z,w in (box,step(bounds)):
        assert bounds[0]<=x<=y<=bounds[1] and bounds[2]<=z<=w<=bounds[3]
verify_box()
def bins(n,k,B):
    # Integer bucket hash only. Its numerical precision is immaterial to validity.
    # Use the signed first-order response to group similar values.
    D=1<<50
    mean=[[int(F(D,2)*(a+b)) for a,b in zip(u,v)] for u,v in zip(*T[:2])]
    diff=[[int(F(D,2)*(a-b)) for a,b in zip(u,v)] for u,v in zip(T[1],T[0])]
    def mv(m,x):return [sum(a*b for a,b in zip(row,x))//D for row in m]
    x=[D//2]*8+[D]
    linear=[]
    for t in range(n):
        linear.append(mv(diff,x));x=mv(mean,x)
    r=[D,0,-D,0,-5*D//16,-3*D//4,5*D//16,3*D//4,0]
    w=mv(list(zip(*[[int(D*b)for b in row] for row in T[2]])),r)
    meanT=list(zip(*mean))
    weights=[0]*n
    for t in range(n-1,-1,-1):
        weights[t]=sum(a*b for a,b in zip(w,linear[t]))
        w=mv(meanT,w)
    ww=weights[:n-k]
    return [round(F(B*v,sum(map(abs,ww))))for v in ww]

def compile_kernel():
    p=HERE/'local_r3_int.so'
    subprocess.run(['/usr/bin/cc','-O3','-std=c11','-fPIC','-shared','r3_integer.c','-o',str(p)],
        cwd=HERE,env={**os.environ,'TMPDIR':str(HERE)},check=True)
    f=C.CDLL(str(p)).r3_integer
    f.argtypes=[C.c_int]*2+[C.c_void_p]*5
    f.restype=C.c_int
    return f

def integers(f,law,p,k,B):
    name,n,_,h,switches=law
    cuts=bins(n,k,B)
    assert len(cuts)==n-k and sum(map(abs,cuts))<4096
    J=(C.c_int32*(n-k))(*cuts)
    H=(C.c_uint64*n)(*[Q if i in switches else h*(Q//8)if i else 0 for i in range(n)])
    E=(C.c_uint64*2)(int(p*Q),int((1-p)*Q))
    M=(C.c_uint64*(9*9*3))(*[int(a*Q)for m in T for row in m for a in row])
    z=(C.c_uint64*8)()
    count=f(n,k,J,H,E,M,z)
    assert count==1+sum(map(abs,cuts))
    return {'p':str(p),'suffix':k,'budget':B,'bins':count,'q60':list(z)}

def bounds(item):
    a=item['q60']
    out={k:(F(a[2*i],Q),1-F(a[2*i+1],Q))for i,k in enumerate(NAME)}
    assert all(0<=lo<=hi<=1 for lo,hi in out.values())
    u,v=out['prior'],out['cubic']
    d,r=out['damage'],out['repair']
    out['net']=(max(v[0]-u[1],r[0]-d[1]),min(v[1]-u[0],r[1]-d[0]))
    return out
