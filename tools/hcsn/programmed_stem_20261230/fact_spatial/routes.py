"""Binary edge-program readout. Explicit ownership supports insertion and withdrawal."""
import numpy as np

DIR='nesw'
V=((0,1),(1,0),(0,-1),(-1,0))


class Domain(ValueError):
    pass


def require(ok):
    if not ok:
        raise Domain('bounds')


def direct_edges(n,edges):
    adj=[set() for _ in range(n)]
    for u,d,v in edges:
        adj[u].add((d,v))
        adj[v].add(((d+2)%4,u))
    return adj


def reference(n,edges,s,t):
    """All simple paths by depth-first search. Bounded by the finite test graphs."""
    adj=direct_edges(n,edges)
    def visit(u,seen,word):
        if u==t:
            yield word
            return
        for d,v in adj[u]:
            if v not in seen:
                yield from visit(v,seen|{v},word+DIR[d])
    paths=sorted(visit(s,{s},''),key=lambda w:(len(w),tuple(DIR.index(c) for c in w)))
    choices=[w for w in paths if len(w)==len(paths[0])]
    return paths,choices


def ref_read(n,edges,s,t):
    paths,shortest=reference(n,edges,s,t)
    if not paths:
        raise Domain('disconnected')
    if len(shortest)>1:
        raise Domain('multiple')
    return ','.join(shortest[0])


class Graph:
    """C[d,u,v] is the count of active primary or inverse edge supports."""
    def __init__(self,n):
        require(type(n) is int and 1<=n<=64)
        self.n=n
        self.count=np.zeros((4,n,n),np.int64)
        self.events={}

    def insert(self,serial,u,d,v):
        require(type(serial) is int and serial>=0 and serial not in self.events
            and all(type(i) is int for i in (u,d,v)) and 0<=u<self.n
            and 0<=v<self.n and 0<=d<4 and u!=v and len(self.events)<65536)
        self.events[serial]=(u,d,v)
        self.count[d,u,v]+=1
        self.count[(d+2)%4,v,u]+=1

    def withdraw(self,serial):
        require(type(serial) is int and serial in self.events)
        u,d,v=self.events.pop(serial)
        self.count[d,u,v]-=1
        self.count[(d+2)%4,v,u]-=1

    @classmethod
    def make(cls,n,edges):
        g=cls(n)
        for j,e in enumerate(edges):
            g.insert(j,*e)
        return g

    def shortest(self,s,t,drop_reverse=False,one_only=False):
        """Propagate from destination; emit a word only for a unique shortest path."""
        require(all(type(i) is int and 0<=i<self.n for i in (s,t)))
        if s==t:
            return ''
        if drop_reverse:
            c=np.zeros_like(self.count)
            for a,b,v in self.events.values():
                c[b,a,v]=1
        else:
            c=(self.count>0).astype(np.int64)
        k=c.sum(axis=0)
        depth=np.full(self.n,-1,np.int64)
        depth[t]=0
        layer=np.zeros(self.n,np.int64)
        layer[t]=1
        for i in range(1,2 if one_only else self.n):
            layer=np.minimum(2,k@layer)*(depth<0)
            if not layer.any():
                break
            depth[layer>0]=i
            if layer[s]>1:
                raise Domain('multiple')
            if layer[s]==1:
                break
        if depth[s]<0:
            raise Domain('disconnected')
        out=[]
        here=s
        while here!=t:
            candidates=np.argwhere(c[:,here,:] & (depth==depth[here]-1))
            require(len(candidates)==1)
            d,here=map(int,candidates[0])
            out.append(DIR[d])
        return ','.join(out)
