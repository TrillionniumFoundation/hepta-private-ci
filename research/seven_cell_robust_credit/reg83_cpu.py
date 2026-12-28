"""General incumbent, nearest feasible grid. Independent CPU evaluation of the score surface."""
from hashlib import sha256
import struct,sys
from lineage_source import check,wire


def nearest(n,d):
    z,r=divmod(n,d)
    return z+int(2*r>d or (2*r==d and z%2==1))


def solve(q,a,b,p):
    if 2*p<q:
        return tuple(q-t for t in solve(q,b,a,q-p)[::-1])
    d=a+b+2
    x,y,z=[nearest(q*(a+i),d) for i in range(3)]
    if 2*a<d:
        y=min(p,max(y,q-p+1))
    else:
        j,k=b*(b+1),2*a*b
        x=y=min(p,nearest(q*(a*j+(a+1)*k),d*(j+k)))
    return x,y,max(p,z)


def score(q,a,b,p):
    l,m,h=solve(q,a,b,p)
    check(l<=m<=p<=h and (m==p or m>q-p) and abs(2*m-q)<=abs(2*l-q))
    d=a+b+2
    return (b*(b+1)*(l*d-q*a)**2+2*a*b*(m*d-q*(a+1))**2
            +a*(a+1)*(h*d-q*(a+2))**2)


def run():
    q=256
    pairs=uppers=0
    digest=sha256()
    rows=[]
    states=[(a,d-2-a) for d in range(5,126) for a in range(1,d-2)]
    for p in range(q//2,q+1):
        n=sum(m+1 if 2*m<=q else q-m+2 for m in range(min(p,q-p+1),p+1))
        scores=[score(q,a,b,p) for a,b in states]
        payload=struct.pack("<%dq"%len(scores),*scores)
        rows.append([p,n,q-p+1,sha256(payload).hexdigest()])
        digest.update(payload)
        pairs+=n
        uppers+=q-p+1
    return dict(grid=q,states=len(states),incumbents=len(rows),pairs=pairs,uppers=uppers,
                scores=(pairs+uppers)*len(states),rows=rows,sha256=digest.hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run()))
