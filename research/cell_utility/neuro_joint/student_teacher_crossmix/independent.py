"""Independent law audit using full catalog vectors and integer sets. No generator or judge imports."""
from hashlib import sha256
from itertools import combinations,permutations,product

import numpy as np

# Bits i of a mask represent the record in position i. Action indices are ordered first by size.
ORDER=(1,2,4,3,5,6,7)
COUNT=np.array([v.bit_count() for v in range(32)],np.int64)


def check(value):
    if not value:
        raise AssertionError("law audit failed")


def catalogs(n):
    # Each integer is (topic id * capacity + site id). Keep all names.
    vocab=2 if n==4 else 3
    data=permutations(range(4)) if n==4 else product(range(6),repeat=5)
    lists=np.array(list(data),np.int64)
    pairs=np.array([2**a+2**b for a,b in combinations(range(n),2)],np.int64)
    pending=np.tile(pairs,len(lists))
    rows=np.repeat(lists,len(pairs),axis=0)
    def eq(x):
        return [((x==x[:,i:i+1])*(1<<np.arange(n))).sum(axis=1) for i in range(n)]
    return pending,eq(rows//vocab),eq(rows%vocab)


def situations(n):
    pending,title,site=catalogs(n)
    empty=pending*0
    end=2**n-1
    # Fields are template, multiplicity, pending, marks, matching title, matching site,
    # status verb (0/1/2), plural, requested mask.
    def status(x):
        active=(pending>>x)&1
        return 2-active,np.where(active,pending,end^pending)
    if n==4:
        for i,j in permutations(range(4),2):
            for k,marked in enumerate(((i,),tuple(sorted((i,j))))):
                order=(*marked,*(x for x in range(4) if x not in marked))
                p=sum(((pending>>x)&1)<<loc for loc,x in enumerate(order))
                m=empty+2**len(marked)-1
                yield k,1,p,m,empty,empty,0,k,m
            verb,group=status(i)
            yield 2,1,pending,empty,title[i],site[i],0,0,title[i]&site[i]
            yield 3,1,pending,empty,title[i],empty,0,1,title[i]
            yield 4,1,pending,empty,empty,site[i],0,1,site[i]
            yield 5,1,pending,empty,title[i],empty,0,0,title[i]
            yield 6,1,pending,empty,title[i],empty,verb,1,title[i]&group
            yield 7,1,pending,empty,empty,site[i],verb,1,site[i]&group
        return
    check(n==5)
    repeated=sum((COUNT[items]>1).astype(np.int64) for items in title)
    for i in range(5):
        yield 0,12,pending,empty,title[i],site[i],0,0,title[i]&site[i]
        yield 1,12,pending,empty,title[i],site[i],0,1,title[i]|site[i]
        available=COUNT[title[i]]>1
        m=empty+(1<<i)
        yield 2,(60//repeated[available]),pending[available],m[available],title[i][available],\
            empty[available],0,1,(title[i]^m)[available]
        yield 7,12,pending,empty,title[i],site[i],0,0,title[i]|site[i]
    yield 3,60,pending,empty,empty,empty,2,1,end^pending
    yield 4,60,pending,empty,empty,empty,1,1,pending
    for a,b,c in combinations(range(5),3):
        m=empty+(1<<a)+(1<<b)+(1<<c)
        yield 5,6,pending,m,empty,empty,0,1,end^m
    for i,j in permutations(range(5),2):
        verb,group=status(i)
        m=empty+(1<<j)
        yield 6,3,pending,m,title[i],empty,verb,1,title[i]&group&~m


def events(n):
    count=np.zeros((8,),np.int64)
    grammar=0
    compact=np.zeros((2,1<<17,8),np.int64)
    raw=0
    for k,coefficient,p,m,t,s,verb,many,target in situations(n):
        check(np.all(target>0))
        raw+=len(p)
        total=np.broadcast_to(coefficient,p.shape)*60
        count[k]+=total.sum()
        code=(p&7)|((m&7)<<3)|((t&7)<<6)|((s&7)<<9)|(COUNT[m>>3]<<12)
        flags=(verb+4*many)<<14
        for j in (0,1):
            ids=code+(flags if j==0 else 0)
            if many:
                # The full mask determines a single requested set, possibly over budget.
                index=np.array([ORDER.index(i) if i in ORDER else 7 for i in range(32)])
                np.add.at(compact[j],(ids,index[target]),total)
            else:
                for i in range(n):
                    keep=((target>>i)&1)>0
                    np.add.at(compact[j,:,i if i<3 else 7],ids[keep],total[keep]//COUNT[target[keep]])
        grammar+=int(total[target<8].sum()) if many else int((total//COUNT[target])[(target&7)>0].sum())
    check(len(set(count))==1 and int(compact[0].sum())==count.sum()==compact[1].sum())
    return compact,dict(catalogs=len(catalogs(n)[0]),branches=raw,mass=int(count.sum()),grammar=grammar)


def translate(n,code):
    p=code&7
    m=code>>3&7
    t=code>>6&7
    s=code>>9&7
    later=code>>12&3
    pre=int(bool(code>>14&1))
    post=int(bool(code>>15&1))
    many=int(bool(code>>16&1))
    hit=p if pre else (7^p if post else 0)
    # For each feature, a three-bit set of the rows on which it holds.
    stats=(m,p,p^7,7,hit,t,0,t,s,0,t&hit,t&hit,t&s)
    features=[]
    for mask in ORDER:
        k=mask.bit_count()
        extended=k>=2
        row=[1,pre,post,many,3,n-3,0,1,0,k,k==1,k==2,k==3,k==3,
             extended and many,extended and not many,m.bit_count()+later,later,
             extended and pre,extended and post]
        for field in stats:
            inside=(field&mask).bit_count()
            outside=bool(field&~mask)
            row.extend((inside,inside==k,outside,extended and inside==k,not outside and inside>0))
        check(len(row)==85)
        features.extend(row)
    score=[sum(v for field,v in zip((m,hit,t,s),(8,4,2,1)) if (1<<i)&field) for i in range(3)]
    winners=sum(2**i for i,v in enumerate(score) if v==max(score))
    primary=ORDER.index(winners) if many else score.index(max(score))
    return bytes(features),primary


def decode(n,table):
    out={}
    for code in np.nonzero(table.sum(axis=1))[0]:
        key,primary=translate(n,int(code))
        if key not in out:
            out[key]=[np.zeros(8,np.int64),primary]
        check(out[key][1]==primary)
        out[key][0]+=table[code]
    digest=sha256()
    for key,(weights,primary) in sorted(out.items()):
        digest.update(key)
        digest.update(np.array([*weights,primary],dtype="<i8").tobytes())
    return digest.hexdigest(),out
