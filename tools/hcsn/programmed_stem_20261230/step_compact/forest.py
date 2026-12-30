"""One byte per vertex. Each support edge retains only its signed unit displacement."""
from model import N,need,edge

OK=N*9
BAD=OK+1
need(BAD<256)


def code(parent,x,y):
    return 9*parent+3*(x+1)+y+1


def unpack(c):
    return c//9,(c%9)//3-1,c%3-1


class Forest:
    def __init__(self):
        self.p=bytearray([OK])*N

    def root(self,node):
        dx=dy=0
        while (c:=self.p[node])<OK:
            node,x,y=unpack(c)
            dx+=x
            dy+=y
        return node,dx,dy

    def add(self,e):
        u,v,dx,dy=edge(e)
        a,x,y=self.root(u)
        b,i,j=self.root(v)
        if a==b:
            if x-i!=dx or y-j!=dy:
                self.p[a]=BAD
                return 'conflict'
            return 'redundant'
        # Join through the observed edge. Reroot the u-chain using only reversed unit edges.
        self.p[b]=max(self.p[a],self.p[b])
        parent=v
        while True:
            old=self.p[u]
            self.p[u]=code(parent,dx,dy)
            if old>=OK:break
            parent=u
            u,x,y=unpack(old)
            dx,dy=-x,-y
        return 'joined'

    def offset(self,u,v):
        need(type(u)==type(v)==int and 0<=u<N and 0<=v<N)
        a,x,y=self.root(u)
        b,i,j=self.root(v)
        if a!=b:return 'disconnected'
        if self.p[a]==BAD:return 'conflict'
        return x-i,y-j

    def check(self):
        need(len(self.p)==N and max(self.p)<=BAD)
        for i in range(N):
            for _ in range(N):
                if self.p[i]>=OK:break
                i=self.p[i]//9
            else:raise ValueError('cycle')


if __name__=='__main__':
    for i in range(OK):need(code(*unpack(i))==i)
    print(OK)
