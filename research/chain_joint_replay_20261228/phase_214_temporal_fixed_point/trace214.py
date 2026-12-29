"""Public synthetic scalar filter experiment with an exact rational oracle."""
import hashlib,itertools,json,platform
from pathlib import Path
from fractions import Fraction
def div0(x,y):
    return (1 if x>=0 else -1)*(abs(x)//y)
def oracle(x,d,t,h):
    return int(Fraction(t*x+h*d,t+h))
def shift(x,d,t,h):
    n=t*(x-d)
    q=div0(n,t+h)
    r=n%(t+h) if n>=0 else -((-n)%(t+h))
    b=d+q
    return b-(b>0 and r<0)+(b<0 and r>0),b
def bench():
    counts=[]
    for bits in [0,32,37,40]:
        S=1<<bits
        R=1<<27
        G=R*S
        digest=hashlib.sha256()
        n=corrected=wide=0
        for x,d,t,h in itertools.product(sorted({-G,-G+1,-S-1,-S,-S+1,-1,0,1,S-1,S,S+1,G-1,G}),
                [-R,-R+1,-1,0,1,R-1,R],[1,2,1024,86400000000],[1,3,1023,2**32,2**63,2**64-1]):
            y,z=shift(x,d*S,t,h)
            if y!=oracle(x,d*S,t,h) or abs(y)>G:raise ValueError('filter')
            n+=1
            corrected+=int(y!=z)
            wide+=int(not -(1<<127)<=h*d*S<(1<<127))
            digest.update((str(y)+'\n').encode())
        counts.append(dict(bits=bits,count=n,adjusted=corrected,wide=wide,digest=digest.hexdigest()))
    return dict(results=counts,synthetic=True,production=False,python=platform.python_version())
if __name__=='__main__':
    b=json.dumps(bench(),sort_keys=True,separators=(',',':')).encode()
    with Path('trace214.json').open('xb')as out:out.write(b)
    print(len(b),hashlib.sha256(b).hexdigest())
