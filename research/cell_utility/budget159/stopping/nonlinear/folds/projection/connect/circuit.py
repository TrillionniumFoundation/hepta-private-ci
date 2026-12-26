"""Select whole interaction channels using normal equations, never next-step labels as inputs."""
from itertools import combinations
import numpy as np


def require(ok):
    if not ok:
        raise ValueError("invalid circuit input or insufficient evidence")


def memory(bits,identity):
    require(bits.ndim==2 and len(bits)==len(identity)>0 and identity.ndim==2)
    require(np.all((bits==0)|(bits==1)))
    valid = np.r_[False,np.all(identity[1:]==identity[:-1],axis=1)]
    require(np.unique(identity,axis=0).shape[0]==int(sum(~valid)))
    current = np.column_stack((bits,np.ones(len(bits),dtype=np.int16)))
    last = np.zeros_like(current)
    last[1:] = current[:-1]*valid[1:,None]
    return np.column_stack((current,last))


def channels(x,widths,keys):
    n,d = x.shape
    require(len(widths)==5 and d==2*(sum(widths)+1) and np.all((x==0)|(x==1)))
    parts = []
    for base in (0,d//2):
        for width in widths:
            rows,cols = np.nonzero(x[:,base:base+width])
            counts = np.bincount(rows,minlength=n)
            parts.append((rows,cols,counts,np.cumsum(counts)-counts))
            base += width
    names,values = [],[]
    for a,b in combinations(range(10),2):
        # Emit only the Cartesian products within the same row.
        rows,cols,_,_ = parts[a]
        _,bsizes,count,first = parts[b]
        pairs = count[rows]
        r = np.repeat(rows,pairs)
        i = np.repeat(cols,pairs)
        j = bsizes[np.arange(len(r))+np.repeat(first[rows]-(np.cumsum(pairs)-pairs),pairs)]
        z = np.zeros((n,16),np.int16)
        z[r,((i+1)*31+(j+1)*17+7*i*j)%16] = 1
        values.append(z)
        names.append((a,b))
    if keys is not None:
        require(keys.shape==(len(x),172) and np.isfinite(keys).all())
        norm = np.linalg.norm(keys,axis=1,keepdims=True)
        require(np.all(norm>0))
        rounded = np.rint(16*keys/norm).astype(np.int16)
        values.append(np.pad(rounded,((0,0),(0,4))))
        names.extend((10,j) for j in range(11))
    return np.column_stack([x,*values]),names


def statistics(x,y):
    z = x.astype(float)
    require(len(z)==len(y)>0 and y.ndim==2 and np.isfinite(z).all())
    require(np.max(np.abs(z))<=16 and len(z)<2**40)
    require(np.all(z==np.rint(z)) and np.all((y==0)|(y==1)) and np.all(y.sum(axis=1)==1))
    return z.T@z,z.T@y


def merge(parts):
    require(len(parts)>0)
    g,r = parts[0]
    out = g.copy(),r.copy()
    for a,b in parts[1:]:
        require(a.shape==g.shape and b.shape==r.shape)
        out[0][:] += a
        out[1][:] += b
    return out


def model(g,r):
    return np.linalg.solve(g+4*np.eye(len(g)),r)


def bytes_sent(width,labels):
    return 8*(width*(width+1)//2+width*labels)


def choose(g,r,width,limit=4):
    # At each round compute the conditional gain of every remaining block.
    n = len(g)
    require(len(r)==n and g.shape==(n,n) and (n-width)%16==0)
    remaining = list(range((n-width)//16))
    require(0<=limit<=len(remaining))
    selection = list(range(width))
    trace = []
    h = g+np.eye(n)*4
    for _ in range(limit):
        u = h[np.ix_(selection,selection)]
        j = r[selection]
        w = np.linalg.solve(u,j)
        cells = width+16*np.array(remaining)[:,None]+np.arange(16)
        m = h[np.ix_(selection,cells.ravel())]
        v = np.linalg.solve(u,m)
        shape = (len(selection),len(remaining),16)
        a = m.reshape(shape).transpose(1,2,0)
        d = h[cells[:,:,None],cells[:,None,:]]-a@v.reshape(shape).transpose(1,0,2)
        b = r[cells]-a@w
        gains = np.sum(b*np.linalg.solve(d,b),axis=(1,2))
        i = int(np.argmax(gains))
        require(gains[i]>=0)
        before = float(np.sum(j*w))
        selection.extend(cells[i].tolist())
        z = r[selection]
        after = float(np.sum(z*np.linalg.solve(h[np.ix_(selection,selection)],z)))
        require(abs(after-before-gains[i])<1.e-7)
        trace.append(dict(index=remaining.pop(i),gain=float(gains[i]),before=before,after=after))
    return selection,trace,np.linalg.solve(h[np.ix_(selection,selection)],r[selection])
