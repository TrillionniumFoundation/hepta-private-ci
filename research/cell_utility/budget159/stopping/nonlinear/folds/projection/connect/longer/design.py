"""Three complete prefixes per row, ordered newest first. Reuse exact per-row pair coding."""
from itertools import combinations
import numpy as np

STATIC = [(2,3),(4,8),(2,6),(4,13)]


def require(cond):
    if not cond:
        raise ValueError("invalid design")


def extend(x,groups):
    n,d = x.shape
    width = d//2
    require(n>=2 and d==2*width and len(groups)==n)
    require(len(set(groups))==1+int(sum(groups[1:]!=groups[:-1])))
    extra = np.zeros((n,width),x.dtype)
    extra[2:] = x[:-2,:width]*(groups[2:]==groups[:-2])[:,None]
    return np.column_stack((x,extra))


def interactions(x,widths,pairs):
    n,d = x.shape
    width = sum(widths)+1
    require(d==3*width and len(widths)==5 and len(pairs)==len(set(pairs)))
    require(np.all((x==0)|(x==1)))
    fields = []
    for start in range(0,d,width):
        for count in widths:
            r,c = np.nonzero(x[:,start:start+count])
            size = np.bincount(r,minlength=n)
            fields.append((r,c,size,np.cumsum(size)-size))
            start += count
    z = np.zeros((n,d+len(pairs)*16),np.int16)
    z[:,:d] = x
    for offset,(a,b) in enumerate(pairs):
        require(0<=a<b<len(fields))
        r,c,_,_ = fields[a]
        _,index,size,base = fields[b]
        step = size[r]
        rows = np.repeat(r,step)
        i = np.repeat(c,step)
        j = index[np.arange(len(i))+np.repeat(base[r]+step-np.cumsum(step),step)]
        z[rows,d+16*offset+((i+1)*31+(j+1)*17+7*i*j)%16] = 1
    return z


PAIRS = list(combinations(range(15),2))
