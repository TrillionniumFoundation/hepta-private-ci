"""Two differentiated translation fields with shared reachability. Pure Python integers."""
from hashlib import sha256
import json
from lex import N,label
from source import need


def edge(e):
    need(type(e)==tuple and len(e)==4 and all(type(k)==int for k in e))
    a,b,x,y=e
    need(0<=a<N and 0<=b<N and max(abs(x),abs(y))<=1)
    return e


class Field:
    def __init__(self):
        self.x=[[0]*N for _ in range(N)]
        self.y=[[0]*N for _ in range(N)]
        self.r=[[int(i==j) for j in range(N)] for i in range(N)]
        self.bad=[0]*N
        self.writes=0
        self.links=0

    def add(self,e):
        u,v,dx,dy=edge(e)
        X,Y,R=self.x,self.y,self.r
        if R[u][v]:
            if X[u][v]!=dx or Y[u][v]!=dy:
                for i,yes in enumerate(R[u]):
                    if yes:self.bad[i]=1
                return 'conflict'
            return 'redundant'
        ls=[i for i,r in enumerate(R[u]) if r]
        rs=[j for j,r in enumerate(R[v]) if r]
        if self.bad[u] or self.bad[v]:
            for i in ls+rs:self.bad[i]=1
        # Two outer products on each oriented cross-block. No prior path to overwrite.
        for i in ls:
            ax=X[i][u]+dx
            ay=Y[i][u]+dy
            for j in rs:
                x=ax+X[v][j]
                y=ay+Y[v][j]
                R[i][j]=R[j][i]=1
                X[i][j],X[j][i]=x,-x
                Y[i][j],Y[j][i]=y,-y
        self.writes+=6*len(ls)*len(rs)
        self.links+=1
        return 'joined'

    def offset(self,a,b):
        need(type(a)==type(b)==int and 0<=a<N and 0<=b<N)
        if not self.r[a][b]:return 'disconnected'
        if self.bad[a]:return 'conflict'
        return self.x[a][b],self.y[a][b]

    def predict(self,q):
        if q is None:return 'query'
        z=self.offset(*q)
        return label(*z) if type(z)==tuple else z

    def digest(self):
        return sha256(json.dumps([self.r,self.x,self.y,self.bad],separators=(',',':')).encode()).hexdigest()


def compile_field(edges):
    f=Field()
    for z in edges:f.add(z)
    return f


def direct(edges,q):
    """Independent propagation of potentials from query subject, including cycle checks."""
    if q is None:return 'query'
    a,b=q
    graph=[[] for _ in range(N)]
    for u,v,x,y in edges:
        graph[u].append((v,x,y))
        graph[v].append((u,-x,-y))
    seen={a:(0,0)}
    pending=[a]
    conflict=False
    while pending:
        u=pending.pop()
        x0,y0=seen[u]
        for v,dx,dy in graph[u]:
            offset=x0+dx,y0+dy
            if v in seen:conflict|=seen[v]!=offset
            else:
                seen[v]=offset
                pending.append(v)
    if b not in seen:return 'disconnected'
    if conflict:return 'conflict'
    return seen[b]


def describe(z):
    if type(z)!=tuple:return z
    x,y=z
    parts=[('above' if y>0 else 'below') if not x else ('upper' if y>0 else 'lower')] if y else []
    if x:parts.append('right' if x>0 else 'left')
    return '-'.join(parts) or 'overlap'


class Journal:
    """Single-writer, bounded evidence journal, copy before swap. Versions never decrease."""
    def __init__(self):
        self.epoch=0
        self.items=()
        self.stack=[]
        self.field=Field()

    def stamp(self):
        return self.epoch,sha256(json.dumps(self.items).encode()).hexdigest(),self.field.digest()

    def apply(self,expected,op,key=None,value=None):
        need(self.stamp()==expected)
        old=self.items
        if op=='undo':
            need(self.stack and key is None and value is None)
            new=self.stack[-1]
        else:
            need(type(key)==str and 1<=len(key)<=64 and len(self.stack)<256)
            d=dict(old)
            if op=='add':
                need(key not in d)
                d[key]=edge(value)
            elif op=='withdraw':
                need(key in d and value is None)
                del d[key]
            elif op=='replace':
                need(key in d)
                d[key]=edge(value)
            else:raise ValueError('operation')
            new=tuple(d.items())
        need(old!=new)
        # Recompute new weights only from the retained support. Cycles may preserve connectivity.
        obj=compile_field(z for _,z in new)
        if op=='undo':self.stack.pop()
        else:self.stack.append(old)
        self.items,self.field=new,obj
        self.epoch+=1
        return self.stamp()
