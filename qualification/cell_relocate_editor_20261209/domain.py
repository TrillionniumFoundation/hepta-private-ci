"""Graph geometry, original finite edit mapping, and an ordinary executable lookup policy."""
import ctypes as C
import hashlib
import heapq
import json
import math
import time
from pathlib import Path

from native_edit import edit
from source_8268_reader import independent_vertices
from source_8274_reader import generate

D=Path(__file__).resolve().parent
I=C.c_int
NATIVE=C.CDLL(str(D/'operators.so'))
PI=C.POINTER(I)
NATIVE.search_moves.argtypes=[I,PI,PI,PI,I,I,C.c_uint64,I,PI]
NATIVE.search_moves.restype=I
NATIVE.fixed_kick.argtypes=[I,PI,PI,C.c_uint64,PI]
NATIVE.fixed_kick.restype=I
NATIVE.move_witness.argtypes=[I,PI,PI,I,I,I,PI]
NATIVE.move_witness.restype=I


def enc(v):
    return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def sha(v):
    return hashlib.sha256(enc(v)).hexdigest()


def seed(*parts):
    return int.from_bytes(hashlib.sha256(enc(parts)).digest()[:8],'big')


def coins(*parts):
    s=seed(*parts);mask=(1<<64)-1
    while True:
        s=(s+0x9e3779b97f4a7c15)&mask;u=s
        u=((u^(u>>30))*0xbf58476d1ce4e5b9)&mask
        u=((u^(u>>27))*0x94d049bb133111eb)&mask
        yield u^(u>>31)


def tape(*parts):
    r=coins(*parts)
    return [next(r)%10,next(r)%10,next(r)%2]


def apply(editor,policy,t):
    a,b=edit(divmod(editor,5),divmod(policy,5),t)
    return 5*a+b


def direct(editor,policy,t):
    p0,p1=divmod(editor,5);a,b=divmod(policy,5)
    amount=1 if t[1]<=2*p1 else 2
    step=amount if t[2] else -amount
    if t[0]<=2*p0:
        a=a+step if 0<=a+step<=4 else a-step
    else:
        b=b+step if 0<=b+step<=4 else b-step
    return 5*a+b


def compile_table():
    before=time.perf_counter_ns()
    buf=bytes(direct(e,q,(i,j,s)) for e in range(25) for q in range(25) for i in range(10) for j in range(10) for s in range(2))
    build_ns=time.perf_counter_ns()-before;before=time.perf_counter_ns()
    tested=0
    for e in range(25):
        for q in range(25):
            for i in range(10):
                for j in range(10):
                    for s in range(2):
                        assert lookup(buf,e,q,(i,j,s))==apply(e,q,(i,j,s));tested+=1
    return buf,dict(bytes=len(buf),original_checks=tested,sha256=hashlib.sha256(buf).hexdigest(),build_ns=build_ns,check_ns=time.perf_counter_ns()-before)


def lookup(table,e,q,t):
    return table[((e*25+q)*10+t[0])*20+t[1]*2+t[2]]


def euclidean(points):
    def dist(a,b):
        v=sum((x-y)**2 for x,y in zip(a,b));r=math.isqrt(v)
        return r+int(4*v>=(2*r+1)**2)
    return [[dist(a,b) for b in points] for a in points]


def shortest(n,edges):
    adj=[[] for _ in range(n)]
    for a,b,w in edges:adj[a].append((b,w));adj[b].append((a,w))
    table=[]
    for origin in range(n):
        d=[1<<40]*n;d[origin]=0;h=[(0,origin)]
        while h:
            v,i=heapq.heappop(h)
            if v!=d[i]:continue
            for j,w in adj[i]:
                vj=v+w
                if vj<d[j]:d[j]=vj;heapq.heappush(h,(vj,j))
        assert max(d)<1<<40
        table.append(d)
    return table


def tour_value(tab,t):
    assert sorted(t)==list(range(len(tab)))
    return sum(tab[a][b] for a,b in zip(t,t[1:]+t[:1]))


class Graph:
    def __init__(self,salt,index):
        start=time.perf_counter_ns();self.i=index;f=index%4
        self.n=n=(48,96)[(index//4)%2];self.family=('uniform','two','jitter','chorded')[f]
        j=(index//4)*4+(0,1,3,2)[f]
        if f<3:
            self.geometry=independent_vertices(salt,j);self.tab=euclidean(self.geometry)
        else:
            self.geometry,_,_=generate(salt,j);self.tab=shortest(n,self.geometry)
        assert len(self.tab)==n and max(max(row) for row in self.tab)<(2**31-1)//(4*n+1)
        assert all(self.tab[a][b]==self.tab[b][a] for a in range(n) for b in range(n))
        self.gsha=sha(self.geometry)
        near=[sorted((b for b in range(n) if b!=a),key=lambda b:(self.tab[a][b],b)) for a in range(n)]
        self.d=(I*(n*n))(*(c for row in self.tab for c in row));self.near=(I*(n*(n-1)))(*(v for row in near for v in row))
        t=[0];seen={0}
        while len(t)<n:
            j=next(j for j in near[t[-1]] if j not in seen);t.append(j);seen.add(j)
        self.initial=t;self.l0=tour_value(self.tab,t);self.setup_ns=time.perf_counter_ns()-start

    def state(self):
        s=(I*195)()
        for i,v in enumerate(self.initial):s[i]=s[96+i]=v
        s[192]=s[193]=self.l0
        return s


def copy_state(s):
    return (I*195).from_buffer_copy(s)


def advance(g,s,q,mode,key,distance_queries,work):
    price=(10,4,6,10)[mode];assert distance_queries%price==0
    before=work[1]
    assert NATIVE.search_moves(g.n,g.d,g.near,s,mode,q,seed(*key),distance_queries//price,work)==0
    assert work[1]-before==distance_queries


def kick(g,s,key,work):
    before=work[1];assert NATIVE.fixed_kick(g.n,g.d,s,seed(*key),work)==0
    assert work[1]-before==g.n


def solve(g,q0,kind,param,key,td=None,meter=None):
    start=time.perf_counter_ns();s=g.state();q=q0;w=(I*12)();events=[];trace=[]
    if meter is not None:meter.update(work=w,epoch=-1)
    mode={'fixed':0,'pure2':1,'pureR':2,'vnd':3,'edit':0,'compiled':0,'shadow':0,'ordinary':0}[kind]
    last_gain=False
    for epoch in range(4):
        if meter is not None:meter['epoch']=epoch
        old=s[193]
        if epoch:kick(g,s,[*key,'kick',epoch],w)
        remaining=30720
        if epoch and kind in ('edit','compiled','shadow','ordinary'):
            t=tape(*key,'offer',epoch)
            if kind=='ordinary':
                # Two predeclared decisions using last completed epoch and current q.
                a,b=divmod(q,5)
                if param==0:new=5*(max(0,a-1) if last_gain else min(4,a+1))+b
                else:new=5*(4-a)+(min(4,b+1) if not last_gain else max(0,b-1))
            else:new=lookup(td,param,q,t) if kind=='compiled' else apply(param,q,t)
            left,right=copy_state(s),copy_state(s)
            advance(g,left,q,0,[*key,'pilot',epoch],2560,w)
            advance(g,right,new,0,[*key,'pilot',epoch],2560,w)
            take=right[193]<left[193] and kind!='shadow'
            events.append([epoch,q,new,t,left[193],right[193],int(take)])
            s=right if take else left;q=new if take else q;remaining-=5120
        advance(g,s,q,mode,[*key,'advance',epoch],remaining,w)
        last_gain=s[193]<old;trace.append([q,s[192],s[193],s[194]])
    cur=list(s[:g.n]);tour=list(s[96:96+g.n]);assert tour_value(g.tab,cur)==s[192] and tour_value(g.tab,tour)==s[193]<=g.l0
    assert w[1]==4*30720+3*g.n and w[9]==3
    return dict(L=s[193],tour=bytes(tour).hex(),cur=bytes(cur).hex(),current=s[192],work=list(w),events=events,trace=trace,wall_ns=time.perf_counter_ns()-start)
