"""Write and audit a Q24 force table. No trained weights or external arrays required."""
import struct, math, hashlib, json, sys
from collections import Counter
from pathlib import Path
Q=1<<24
def require(x):
    if not x:raise ValueError('table or integer constraint failed')
def sha(b):return hashlib.sha256(b).hexdigest()
def f(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def phi(y):return .5*math.erfc(-y/math.sqrt(2))
def make_table():
    grid=list(map(f,[.015,.30,.585,.870]))
    edges=[0]+[(x+y)/2 for x,y in zip(grid,grid[1:])]
    step=.25
    vol=.23
    scale=vol*math.sqrt(step)
    buf=bytearray()
    worst=0
    for i in range(4097):
        d=-5+10*i/4096
        for x in grid:
            m=math.exp(-2*d*x/(vol*vol))
            live=[phi((x+d*step-y)/scale)-m*phi((-x+d*step-y)/scale) for y in edges]
            hit=phi((-x-d*step)/scale)+m*phi((-x+d*step)/scale)
            row=[a-b for a,b in zip(live,live[1:])]+[live[-1],hit]
            require(min(row)>-1e-12 and abs(sum(row)-1)<1e-12)
            stored=[f(min(1,max(0,v)))for v in row]
            worst=max(worst,abs(sum(stored)-1))
            buf.extend(struct.pack('<5f',*stored))
    return buf,worst
def integer_rows(buf):
    raw=[];fixed=[];deficits=Counter()
    for row in struct.iter_unpack('<5f',buf):
        q=[math.floor(x*Q+.5)for x in row]
        raw.extend(q)
        d=Q-sum(q)
        deficits[d]+=1
        k=max(range(5),key=q.__getitem__)
        q[k]+=d
        require(min(q)>=0 and sum(q)==Q)
        fixed.append(tuple(q))
    return raw,fixed,deficits
def digest_rows(rows):
    h=hashlib.sha256()
    for row in rows:h.update(struct.pack('<5I',*row))
    return h.hexdigest()
def round_row(numerators,den):
    require(len(numerators)==5 and min(numerators)>=0 and sum(numerators)==Q*den)
    y=[x//den for x in numerators]
    order=sorted(range(5),key=lambda j:(-(numerators[j]%den),j))
    for j in order[:Q-sum(y)]:y[j]+=1
    require(min(y)>=0 and sum(y)==Q)
    return tuple(y)
def transition(weights,d):
    require(type(d)==int and -5*Q<=d<=5*Q)
    den=10*Q
    i=min(4095,(d+5*Q)*4096//den)
    t=(d+5*Q)*4096-den*i
    require(0<=i<=4095 and 0<=t<=den)
    return tuple(round_row([(den-t)*a+t*b for a,b in zip(weights[4*i+r],weights[4*i+r+4])],den)for r in range(4))
def update(mass,matrix):
    require(len(mass)==5 and all(type(x)==int and 0<=x<=Q for x in mass) and sum(mass)==Q)
    return round_row([sum(mass[i]*matrix[i][j]for i in range(4))+(mass[-1]*Q if j==1 else 0)for j in range(5)],Q)
def report():
    buf,worst=make_table()
    raw,fixed,deficits=integer_rows(buf)
    require(len(fixed)==4*4097 and len(raw)==81940)
    plain=sha(struct.pack('<81940I',*raw));built=digest_rows(fixed)
    require(plain=='b70c7dcb6a8813fd2fe087d84804bd0ac1fe3d82c77ee4b10c1e08d25d415f1c')
    L=max(sum(abs(a-b)for a,b in zip(fixed[i],fixed[i+4]))for i in range(len(fixed)-4))
    m=(0,Q,0,0,0);path=[]
    for i in range(8193):
        d=-5*Q+i*10*Q//8192
        tr=transition(fixed,d)
        if not i%2:require(tr==tuple(fixed[2*i:2*i+4]))
        m=update(m,tr)
        path.append(m)
    require(update((0,0,0,0,Q),tr)==(0,Q,0,0,0))
    require(built=='389fa4c95a11d762f5462461dffbb1b03ede27ec6a109d1d380e8190ae0930d2' and L==71048)
    require(digest_rows(path)=='4b7a10dbb7c491ecab45886fa2118a45d213bf2f20aaa505e21fbdad3951ad5b')
    return dict(floats_sha=sha(buf),worst=worst,plain_sha=plain,balanced_sha=built,
         row_correction=dict(sorted(deficits.items())),max_adjacent_ticks=L,
         trajectory_digest=digest_rows(path),steps=len(path),last=m)
if __name__=='__main__':
    proof=report()
    if len(sys.argv)>1:
        require(len(sys.argv)==2)
        _,rows,_=integer_rows(make_table()[0])
        with Path(sys.argv[1]).open('xb')as f:
            for row in rows:f.write(struct.pack('<5I',*row))
    print(json.dumps(proof))