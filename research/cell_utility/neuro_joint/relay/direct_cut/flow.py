"""Small integer max-flow solver and independent feasibility / cut verifier."""
from collections import deque

from stream_owner import require


def flow(vertices,edges):
    graph = [[] for _ in range(vertices)]
    for (a,b),value in edges.items():
        require(0<=a<vertices and 0<=b<vertices and a!=b and type(value) is int and value>0,"edge")
        graph[a].append([b,len(graph[b]),value])
        graph[b].append([a,len(graph[a])-1,0])
    supply = sum(v for (u,_),v in edges.items() if u==0)
    while True:
        depth = [-1]*vertices
        depth[0] = 0
        queue = deque([0])
        while queue:
            a = queue.popleft()
            for b,_,cap in graph[a]:
                if cap and depth[b]<0:
                    depth[b] = depth[a]+1
                    queue.append(b)
        if depth[1]<0:
            break
        pointers = [0]*vertices

        def push(a,limit):
            if a==1:
                return limit
            while pointers[a]<len(graph[a]):
                edge = graph[a][pointers[a]]
                b,back,cap = edge
                if cap and depth[b]==depth[a]+1:
                    amount = push(b,min(limit,cap))
                    if amount:
                        edge[2] -= amount
                        graph[b][back][2] += amount
                        return amount
                pointers[a] += 1
            return 0

        while push(0,supply):
            pass
    require(all((b,a) not in edges for a,b in edges),"opposite original edges")
    assigned = {(a,b):edges[a,b]-v for a,row in enumerate(graph) for b,_,v in row if (a,b) in edges}
    return assigned,{i for i,d in enumerate(depth) if d>=0}


def verify(vertices,edges,assigned,side):
    require(0 in side and 1 not in side and side<=set(range(vertices)),"cut")
    require(edges.keys()==assigned.keys(),"edge list")
    balance = [0]*vertices
    cut = 0
    for (a,b),cap in edges.items():
        value = assigned[a,b]
        require(type(value) is int and 0<=value<=cap,"capacity")
        balance[a] -= value
        balance[b] += value
        if a in side and b not in side:
            cut += cap
            require(value==cap,"cut saturation")
        elif b in side and a not in side:
            require(value==0,"counter flow")
    require(balance[0]==-balance[1] and not any(balance[2:]),"conservation")
    require(balance[1]==cut,"flow / cut")
    return dict(vertices=vertices,edges=len(edges),flow=balance[1],cut=cut,
                conservation=True,saturated=True,capacities=True)
