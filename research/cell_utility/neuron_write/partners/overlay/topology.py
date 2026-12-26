"""Physical forwarding and separate logical permissions. No routing decision reads the evaluation labels."""
from collections import Counter,deque
from ..policy import SIZE

GRAPHS = ("complete","ring","star","circulant","four")
ALL = tuple(range(SIZE))


def graph(name):
    targets = dict(complete=lambda i:ALL,ring=lambda i:[(i+1)%SIZE],
                   star=lambda i:ALL if i==0 else (0,),
                   circulant=lambda i:[(i+k)%SIZE for k in (1,4,12,24)],
                   four=lambda i:[(4*i+d)%SIZE for d in range(4)])
    if name not in targets:
        raise ValueError("unknown graph")
    return tuple(tuple(sorted(set(targets[name](i))-{i})) for i in ALL)


def search(g,start,absent=None):
    paths = {start:()}
    q = deque([start])
    while q:
        a = q.popleft()
        for v in g[a]:
            if v not in paths and v!=absent:
                paths[v] = paths[a]+((a,v),)
                q.append(v)
    return paths


class Scheme:
    def __init__(self,name):
        self.g = g = graph(name)
        self.paths = tuple(search(g,i) for i in ALL)
        if any(len(p)!=SIZE for p in self.paths):
            raise ValueError("disconnected")
        self.tree = tuple(tuple(path[-1] for path in p.values() if path) for p in self.paths)
        self.children = tuple(tuple(tuple(b for a,b in edges if a==i) for i in ALL) for edges in self.tree)

    def metrics(self):
        lost = []
        for i in ALL:
            lost.append(sum(SIZE-1-len(search(self.g,j,i)) for j in ALL if j!=i))
        histogram = Counter(len(p) for z in self.paths for p in z.values() if p)
        return dict(links=sum(map(len,self.g)),max_out=max(map(len,self.g)),diameter=max(histogram),
                    distance={str(k):v for k,v in histogram.items()},lost_after_removal=lost,
                    worst_lost=max(lost),surviving_pairs=(SIZE-1)*(SIZE-2))


def cost(scheme,registry,packets):
    """All directed transmissions, including each return hop. Sizes are exact encoded lengths."""
    send,recv = Counter(),Counter()
    by_kind = Counter()
    hops = Counter()
    links = set()
    peak = 0
    def charge(path,size,kind):
        for a,b in path:
            send[a] += size
            recv[b] += size
            links.add((a,b))
        by_kind[kind] += len(path)*size
        hops[kind] += len(path)
    for owner,amount in enumerate(registry):
        charge(scheme.tree[owner],amount,"registration")
    for i,j,size,reply in packets:
        path = scheme.paths[i][j]
        back = scheme.paths[j][i]
        charge(path,size,"query")
        charge(back,reply,"answer")
        peak = max(peak,size*len(path)+reply*len(back))
    if sum(send.values())!=sum(recv.values()) or sum(send.values())!=sum(by_kind.values()):
        raise ArithmeticError("byte totals")
    return dict(sent=[send[i] for i in ALL],received=[recv[i] for i in ALL],
                bytes=dict(by_kind),hops=dict(hops),used=len(links),peak=peak)


def combine(records):
    def sums(key):
        total = Counter()
        for row in records:
            total.update(row[key])
        return dict(total)
    amounts = sums("bytes")
    hops = sums("hops")
    loads = [sum(r["sent"][i]+r["received"][i] for r in records) for i in ALL]
    n = sum(amounts.values())
    if sum(loads)!=2*n:
        raise ArithmeticError("endpoint loads")
    return dict(total=n,bytes=amounts,hops=hops,busiest=max(loads),least=min(loads),
                used=sum(r["used"] for r in records),peak=max(r["peak"] for r in records))
