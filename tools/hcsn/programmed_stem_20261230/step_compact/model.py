"""Two gauge-fixed signed coordinate columns. Six byte fields per entity, no edge list."""
from pathlib import Path
import sys
P=Path(__file__).resolve().parents[1]/'step_field'
sys.path.insert(0,str(P))
from field import N,edge,need,describe,compile_field,direct,Field

SIZE=6*N
ZERO=32


class Packed:
    def __init__(self):
        self.c=bytearray(range(N))
        self.nxt=bytearray(range(N))
        self.size=bytearray([1])*N
        self.bad=bytearray(N)
        self.x=bytearray([ZERO])*N
        self.y=bytearray([ZERO])*N

    def image(self):
        return b''.join([self.c,self.nxt,self.size,self.bad,self.x,self.y])

    def add(self,e):
        u,v,dx,dy=edge(e)
        a,b=self.c[u],self.c[v]
        if a==b:
            if self.x[u]-self.x[v]!=dx or self.y[u]-self.y[v]!=dy:
                self.bad[a]=1
                return 'conflict',0
            return 'redundant',0
        if self.size[a]<self.size[b]:
            a,b=b,a
            u,v=v,u
            dx,dy=-dx,-dy
        sx=self.x[u]-self.x[v]-dx
        sy=self.y[u]-self.y[v]-dy
        j=v
        while True:
            self.c[j]=a
            self.x[j]+=sx
            self.y[j]+=sy
            j=self.nxt[j]
            if j==v:break
        self.nxt[u],self.nxt[v]=self.nxt[v],self.nxt[u]
        n=self.size[b]
        self.size[a]+=n
        self.size[b]=0
        self.bad[a]|=self.bad[b]
        self.bad[b]=0
        return 'joined',int(n)

    def offset(self,a,b):
        need(type(a)==type(b)==int and 0<=a<N and 0<=b<N)
        if self.c[a]!=self.c[b]:return 'disconnected'
        if self.bad[self.c[a]]:return 'conflict'
        return self.x[a]-self.x[b],self.y[a]-self.y[b]

    def check(self):
        need(len(self.image())==SIZE)
        found=set()
        for c,k in enumerate(self.size):
            if not k:
                need(not self.bad[c])
                continue
            need(self.c[c]==c and self.x[c]==self.y[c]==ZERO)
            i=c
            for _ in range(k):
                need(i not in found and self.c[i]==c)
                found.add(i)
                need(abs(self.x[i]-ZERO)<k and abs(self.y[i]-ZERO)<k)
                i=self.nxt[i]
            need(i==c)
        need(len(found)==N)


class Static:
    """Strong nonincremental control. Recompute potentials in one graph traversal."""
    def __init__(self,edges):
        g=[[] for _ in range(N)]
        self.c=[-1]*N
        self.x=[0]*N
        self.y=[0]*N
        self.bad=[0]*N
        for a,b,dx,dy in edges:
            edge((a,b,dx,dy))
            g[a].append((b,-dx,-dy))
            g[b].append((a,dx,dy))
        for r in range(N):
            if self.c[r]>=0:continue
            self.c[r]=r
            stack=[r]
            while stack:
                u=stack.pop()
                for v,dx,dy in g[u]:
                    x=self.x[u]+dx
                    y=self.y[u]+dy
                    if self.c[v]<0:
                        self.c[v]=r
                        self.x[v],self.y[v]=x,y
                        stack.append(v)
                    elif self.x[v]!=x or self.y[v]!=y:self.bad[r]=1

    offset=Packed.offset
