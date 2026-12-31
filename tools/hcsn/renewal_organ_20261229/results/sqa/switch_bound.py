"""Exact finite-horizon A18 reachability, optional aggregate restart accounting."""
from pathlib import Path
from collections import Counter
import json,hashlib,itertools,sys
Q=262143
M=((185844,0,14306,208423,53720),(185844,13523,44769,131753,43463))
C=(131071,147031)
def need(x,msg):
    if not x:raise ValueError(msg)
def step(before,b):
    u,v,w,x,y=M[b]
    out=set()
    for B,A in before:
        p=(u*B+v*A+131071)//Q+w
        r=(x*A+131071)//Q+y
        for e,f in itertools.product((-1,0,1),repeat=2):out.add((min(Q,max(0,p+e)),min(Q,max(0,r+f))))
    return out
def states():
    current={0:{C}}
    yield current
    for n in range(8):
        nxt={}
        for h,before in current.items():
            for s in [0,1]:
                key=h//2+128*s
                need(key not in nxt,'chronology')
                nxt[key]=step(step(before,1-s),s)
        current=nxt;yield current
def minimum_steps(h):return 0 if h==0 else 8-((h&-h).bit_length()-1)
def parts(d):
    out={}
    for label,key in [('full',lambda h:h),('rows',lambda h:h>>6),('columns',lambda h:h>>7)]:
        n=Counter();z=Counter();a=Counter()
        for h,r in d.items():
            k=key(h);n[k]+=len(r);z[k]+=1;a[k]+=len({x[1]for x in r})
        out[label]=dict(classes=len(n),max_AB=max(n.values()),extra_AB=(max(n.values())-1).bit_length(),
          max_A=max(a.values()),extra_A=(max(a.values())-1).bit_length(),max_words=max(z.values()),
          extra_words=(max(z.values())-1).bit_length())
    return out
def aggregate(observed,choices):
    counts=Counter()
    for (table,questions),moves in zip(observed,choices,strict=True):
        n=len(table)-1;w=len(table[0]);slots=[0]*(n+w)
        need(len(moves)==len(questions)<=8,'length')
        for t,selected in enumerate(moves,1):
            bits={k for i,j in selected for k in (i,n+j)}
            for i,h in enumerate(slots):
                x=h//2+128*(i in bits);r=x&(192 if i<n else 128)
                slots[i]=x
                counts['states']+=1
                counts['fixed_8']+=8
                counts['full_replay']+=t
                counts['minimal_suffix']+=minimum_steps(x)
                counts['minimal_recent']+=minimum_steps(r)
                counts['lost_history']+=x!=r
                counts['empty']+=x==0
                counts['zero_top_only']+=x!=0 and r==0
                if t<len(moves):
                    counts['next_query_slots']+=1
                    counts['next_query_lost']+=x!=r
    return counts
def read(path,pin):
    raw=Path(path).read_bytes();need(hashlib.sha256(raw).hexdigest()==pin,'identity')
    return [json.loads(z)for z in raw.splitlines()]
def main(inp,initial,edited):
    alltimes={};rows=[]
    for t,d in enumerate(states()):
        need(len(d)==1<<t,'prefix')
        for h,r in d.items():alltimes.setdefault(h,set()).update(r)
        rows.append(dict(t=t,states=sum(map(len,d.values())),views=parts(d)))
    A={}
    for h,points in alltimes.items():
        for b,a in points:need(A.setdefault(a,h)==h,'alias')
    boards=read(inp,'79ac61326e8dfecbf8127e2b29e40f847f0d110245f369bd3873c6b900df50c2')
    return dict(synthetic=rows,unknown_clock_0_to_8=parts(alltimes),
      initial=aggregate(boards,read(initial,'b5af053383f648af99b6ba5194eedd4fcca514e5ae41c9c8bdfb36f3881c6fcc')),
      g6=aggregate(boards,read(edited,'650853a853472114838d4c3eb182a10d503e86e898868a5724b342f50c9b479e')))
if __name__=='__main__':print(json.dumps(main(*sys.argv[1:]),sort_keys=True,separators=(',',':')))
