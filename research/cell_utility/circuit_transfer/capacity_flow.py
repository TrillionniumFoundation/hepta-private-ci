"""Integer transportation with sparse rows and exact primal/dual checks."""
from heapq import heappush,heappop


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def certify(demand,cap,prices,x,v):
    """Eliminate row prices by taking the maximum residual utility."""
    check(len(demand)==len(prices)==len(x) and len(cap)==len(v),"shape")
    check(all(type(a) is int and a>=0 for a in (*demand,*cap,*v)),"amount")
    used = [0]*len(cap)
    primal = 0
    dual = sum(a*b for a,b in zip(v,cap))
    for d,row,part in zip(demand,prices,x):
        check(row and all(type(j) is int and 0<=j<len(cap) and type(z) is int
                          for j,z in row.items()),"columns")
        check(all(type(j) is int and j in row and type(f) is int and f>0
                  for j,f in part.items()) and sum(part.values())==d,"row")
        u = max(z-v[j] for j,z in row.items())
        dual += d*u
        for j,f in part.items():
            used[j] += f
            primal += f*row[j]
            check(u+v[j]==row[j],"edge gap")
    check(all(a<=b and (a==b or not p) for a,b,p in zip(used,cap,v)),"capacity or price gap")
    check(primal==dual,"objective gap")
    return primal


def prices_for(cap,rows,flow):
    # A used edge to k requires v[j] >= v[k] + a[j] - a[k] for every candidate j.
    v = [0]*len(cap)
    for _ in cap:
        old = v[:]
        for a,x in zip(rows,flow):
            for k in x:
                u = a[k]-v[k]
                for j,z in a.items():
                    if v[j]<z-u:
                        v[j] = z-u
        if old==v:
            return v
    raise ValueError("inconsistent price cycle")


def solve(demand,cap,prices):
    m,n = len(demand),len(cap)
    check(m==len(prices)>0 and n>0 and all(type(x) is int and x>0 for x in demand)
          and all(type(x) is int and x>=0 for x in cap),"transport")
    # Source 0, m groups, n destinations, terminal.
    sink = 1+m+n
    adj = [[] for _ in range(sink+1)]
    def link(i,j,qty,cost):
        a = [j,qty,cost,None]
        b = [i,0,-cost,a]
        a[3] = b
        adj[i].append(a)
        adj[j].append(b)
        return b

    left = sum(demand)
    reverse = []
    for g,(count,row) in enumerate(zip(demand,prices),1):
        check(row and all(type(j) is int and 0<=j<n and type(z) is int
                          for j,z in row.items()),"reward matrix")
        link(0,g,count,0)
        best = max(row.values())
        reverse.append({j:link(g,m+1+j,left+1,best-row[j]) for j in sorted(row)})
    for j,count in enumerate(cap):
        link(m+1+j,sink,count,0)

    p = [0]*len(adj)
    while left:
        dist = [None]*len(adj)
        prev = [None]*len(adj)
        dist[0] = 0
        q = [(0,0)]
        while q:
            cost,i = heappop(q)
            if dist[i]!=cost:
                continue
            for j,w,c,back in adj[i]:
                if w:
                    alt = cost+c+p[i]-p[j]
                    check(alt>=cost,"negative reduced cost")
                    if dist[j] is None or alt<dist[j]:
                        dist[j],prev[j] = alt,back
                        heappush(q,(alt,j))
        check(dist[sink] is not None,"insufficient capacity")
        for j,d in enumerate(dist):
            if d is not None:
                p[j] += d
        u,size = sink,left
        while u:
            a = prev[u]
            size = min(size,a[3][1])
            u = a[0]
        u = sink
        while u:
            a = prev[u]
            a[1] += size
            a[3][1] -= size
            u = a[0]
        left -= size
    flow = [{j:a[1] for j,a in group.items() if a[1]} for group in reverse]
    for links in adj:
        for a in links:
            a[3] = None
    v = prices_for(cap,prices,flow)
    value = certify(demand,cap,prices,flow,v)
    return value,flow,v
