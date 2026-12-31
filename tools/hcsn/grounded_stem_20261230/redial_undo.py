"""Reference host-side journal code. No hardware, graph or external I/O."""
from hashlib import sha256
from math import comb
import json

K=65535

def need(test,reason):
    if not test:
        raise ValueError(reason)

def triple(t):
    need(type(t) in (list,tuple) and len(t)==3 and all(type(v) is int for v in t)
         and K>=t[0]>=t[1]>=t[2]>=0,'triple')

def _blocks(q,dn,age,k):
    triple(q)
    need(type(age) is int and type(k) is int and 0<=age<=k<=16,'shift')
    M=1<<k
    need(q[0]*M<=K and q[0]+dn<=K,'high words')
    L=max(0,(K-dn+1)*(M//2)-q[0]*M) if k>age else 0
    need(L<M,'nonminimal shift')
    i=0
    while i<3:
        j=i+1
        while j<3 and q[j]==q[i]:
            j+=1
        n=j-i
        offset=comb((0 if i else L)+n-1,n)
        yield i,j,offset,comb(M+n-1,n)-offset
        i=j

def pack(old,delta,age=0):
    triple(old)
    triple(delta)
    need(type(age) is int and 0<=age<=16,'age')
    k=age
    while (old[0]>>k)+delta[0]>K:
        k+=1
    M=1<<k
    q=[v>>k for v in old]
    after=[v+d for v,d in zip(q,delta,strict=True)]
    triple(after)
    residue=0
    size=1
    for i,j,offset,radix in _blocks(q,delta[0],age,k):
        local=sum(comb(old[h]%M+j-h-1,j-h) for h in range(i,j))-offset
        need(0<=local<radix,'low words')
        residue+=local*size
        size*=radix
    return dict(shift=k,residue=residue,bits=(size-1).bit_length(),
                possibilities=size,kept=q,after=after)

def unpack(after,delta,age,token):
    triple(after)
    triple(delta)
    k=token['shift']
    rank=token['residue']
    need(type(rank) is int and 0<=rank<(1<<48),'rank')
    q=[v-d for v,d in zip(after,delta,strict=True)]
    recovered=[]
    for i,j,offset,radix in _blocks(q,delta[0],age,k):
        rank,t=divmod(rank,radix)
        t+=offset
        top=(1<<k)-1
        for h in range(i,j):
            l=0
            while l<top:
                mid=(l+top+1)//2
                if comb(mid+j-h-1,j-h)<=t:
                    l=mid
                else:
                    top=mid-1
            t-=comb(l+j-h-1,j-h)
            recovered.append(l)
            top=l
        need(t==0,'unrank')
    need(rank==0,'unused code')
    old=[(v<<k)+r for v,r in zip(q,recovered,strict=True)]
    f=pack(old,delta,age)
    need(f['shift']==k and f['residue']==token['residue'] and f['after']==list(after),'inverse')
    return old

def selftest():
    rows=[]
    for old in [[0,0,0],[1547,23,0],[K-1,K-1,K-1],[K,K,K],[K,32769,32768],[K,0,0]]:
        for d in [[0,0,0],[1,1,0],[3784,3746,2046],[K-1,2,1],[K,K,K]]:
            for age in range(17):
                r=pack(old,d,age)
                need(unpack(r['after'],d,age,r)==old,'inverse')
                rows.append([r['shift'],r['residue'],r['bits'],*r['after']])
                try:
                    unpack(r['after'],d,age,dict(shift=r['shift'],residue=r['possibilities']))
                except ValueError:
                    continue
                raise AssertionError('invalid code')
    pin=sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
    need(pin=='1cd16c332d68c2402a677e6fbe352c6784b69a13c81fe0d39166857769f05812','cross-runtime vectors')
    return dict(roundtrips=len(rows),denied=len(rows),sha256=pin)

if __name__=='__main__':
    print(json.dumps(selftest(),sort_keys=True,separators=(',',':')))
