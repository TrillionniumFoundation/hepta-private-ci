"""Independent lookup using literal byte suffixes and ordered host binary64."""
import numpy as np
from tree_native import require


def table(t,w):
    index = {}
    for row,name in enumerate(t.keys.tolist()):
        k = []
        while name!=1:
            k.append(name&31)
            name >>= 5
            require(name and k[-1]<29,"symbol")
        index[bytes(reversed(k))] = row
    return index,w


def lookup(src,h):
    idx,w = src
    tail = h[-6:]
    while tail not in idx:
        tail = tail[1:]
    return w[idx[tail]].tolist()


def scalar(models,prefixes):
    cells = [table(t,w) for t,w in models]
    outputs = []
    paths = []
    for x in prefixes:
        require(len(x)==8 and max(x)<29,"expected exactly eight observations")
        p,q,r = (1./3,)*3
        h = b""
        code = 0
        for t in range(16):
            a,b,c = [lookup(m,h) for m in cells]
            if t<8:
                y = x[t]
            else:
                y = max(range(30),key=lambda i: (p*a[i]+q*b[i])+r*c[i])
            u,v,w = p*a[y],q*b[y],r*c[y]
            den = (u+v)+w
            p,q,r = u/den,v/den,w/den
            leader = (p,q,r).index(max(p,q,r))
            code = 4*code+(leader+1)
            h += bytes((y,))
            if y==29:
                break
        paths.append(code)
        outputs.append(h[8:].ljust(8,bytes([29])))
    return (np.frombuffer(b"".join(outputs),dtype=np.uint8).reshape(-1,8),
            np.array(paths,dtype="<u8"))
