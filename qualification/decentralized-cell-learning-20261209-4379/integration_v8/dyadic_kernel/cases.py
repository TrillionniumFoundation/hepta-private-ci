"""Controlled interleaved clocks and odd regrouping. No padding in application data."""
from pathlib import Path
import json,random,hashlib
from collections import defaultdict
SEED=6184379
WIDTHS=['one','three','five','seven','all','rotate','backward','shuffle']
MODES=['native','padded','split','poly']
N,T=33,8
def design():
    r=random.Random(SEED)
    cases=[]
    durations=[]
    for ep in range(N):
        rows=[];micros=[];last=0.
        for j,a in enumerate([5000,12500,25000,37500]):
            order=[a,100000-a]
            if ((ep*(2*j+1)+ep//(2+j)+j)%2):order.reverse()
            micros.extend(order)
        for t in range(T):
            boundary=(-1 if (t+ep)%2 else 1)*r.randrange(4,57)/256
            a=r.randrange(-2048,2049)/1024
            b=r.randrange(-2048,2049)/1024
            label=(3*a-2*b+last+boundary)/8
            rows.append([a,b,boundary,label])
            last=a
        cases.append(rows)
        durations.append(micros)
    assert len(set(tuple(x) for row in cases for x in row))==N*T
    assert set(map(sum,durations))=={400000}
    return dict(seed=SEED,fields=['x0','x1','boundary','target'],ticks_us=durations,episodes=cases)
def blob():return (json.dumps(design(),sort_keys=True,separators=(',',':'))+'\n').encode()
def plan(ticks,mode,kind):
    assert mode in MODES and kind in WIDTHS
    grid=[]
    stable={'one':1,'three':3,'five':5,'seven':7,'all':33}
    for tick in range(T):
        buckets=defaultdict(list)
        for i,row in enumerate(ticks):buckets[sum(row[:tick]),row[tick]].append(i)
        assert len(buckets)>=2
        parts=[]
        for k,((clock,dt),ids) in enumerate(sorted(buckets.items())):
            if kind in ('rotate','backward','shuffle'):
                random.Random(SEED+tick*313+k*7).shuffle(ids)
                if kind=='shuffle':
                    random.Random(SEED+tick*101+999).shuffle(ids)
            j=0
            while ids:
                width=stable.get(kind,[1,7,5,9,3,11][(tick+k+j)%6])
                cut=ids[:width]
                ids=ids[width:]
                if kind=='backward':cut.reverse()
                sub=[[e] for e in cut] if mode=='split' else [cut]
                for logical in sub:
                    physical=logical+logical if mode=='padded' and len(logical)==1 else logical[:]
                    parts.append((clock,dt,logical,physical))
                j+=1
        if kind=='backward':parts.reverse()
        assert sorted(a for _,_,batch,_ in parts for a in batch)==list(range(N))
        grid.append(parts)
    return grid
if __name__=='__main__':
    print(hashlib.sha256(blob()).hexdigest())
    for k in WIDTHS:
        s=plan(design()['ticks_us'],'padded',k)
        print(k,sum(len(t) for t in s),sum(len(d)!=len(p) for step in s for _,_,d,p in step),sorted(set(len(d) for step in s for _,_,d,p in step)))
