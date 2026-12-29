"""Exact minimum number of contiguous groups admitting affine floors.
These are descriptive bounds on two particular fixtures, not a proposal for a protocol clock.
"""
import argparse,csv,hashlib,io,json,sys
from pathlib import Path
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from clock_math import need,pair
NS=10**9
def read(rows):
    seen={key:[] for key in ['first','second']}
    for r in csv.DictReader(io.StringIO(rows.decode())):
        if r['stage']=='drop_open':
            need(not r['explicit_second'],'no time input on reopen')
            continue
        key=r['process'];entry=tuple(int(r[k])for k in ['height','explicit_second','relative_start_ns','relative_end_ns'])
        seen[key].append(entry)
    for trace in seen.values():
        need(len(trace)==85 and all(a[0]<=b[0] and a[1]<=b[1] and a[3]<b[2] for a,b in zip(trace,trace[1:])),'ordered trace')
    return seen
def band(trace):
    # A strictly positive slope can always be selected for a single repeated second.
    lo=F(0);hi=None
    for (_,x,a,b),(_,y,c,d)in combinations(trace,2):
        lo=max(lo,F((y-x-1)*NS,d-a))
        yhi=F((y-x+1)*NS,c-b)
        hi=yhi if hi is None else min(hi,yhi)
        if lo>=hi:return None
    return lo,hi
def select(interval):
    lo,hi=interval
    return lo+1 if hi is None else (lo+hi)/2
def witness(trace,r):
    lo=max(s-r*b/NS for _,s,a,b in trace)
    hi=min(s+1-r*a/NS for _,s,a,b in trace)
    need(lo<hi and r>0,'intercept exists')
    k=(lo+hi)/2
    for h,s,a,b in trace:
        t=max(F(a),F(s-k)*NS/r)
        need(a<=t<=b and (r*t/NS+k)//1==s,'floor witness '+str(h))
    return dict(rate=pair(r),intercept=pair(k),samples=len(trace))
def solve(traces,shared_rate):
    n=55
    @lru_cache(None)
    def segments(i,j):
        # Height range (i,j]. No cuts within the same protocol height.
        return {key:[r for r in trace if i<r[0]<=j] for key,trace in traces.items()}
    @lru_cache(None)
    def possible(i,j):
        regs={k:band(t)for k,t in segments(i,j).items()}
        if any(v is None for v in regs.values()):return None
        if shared_rate:
            lower=max(x[0]for x in regs.values())
            upper=min((x[1]for x in regs.values()if x[1]is not None),default=None)
            if upper is not None and lower>=upper:return None
            return dict.fromkeys(regs,select((lower,upper)))
        return {key:select(x)for key,x in regs.items()}
    # Work backwards. Once a segment is infeasible, all supersets are infeasible.
    d=[0];counts=[1];prev=[[]]
    for j in range(1,n+1):
        best=n+1;ways=0;pred=[]
        for i in range(j-1,-1,-1):
            if possible(i,j)is None:break
            cost=d[i]+1
            if cost<best:best=cost;ways=0;pred=[]
            if best==cost:ways+=counts[i];pred.append(i)
        need(pred and ways>0,'feasible singleton')
        d.append(best);counts.append(ways);prev.append(pred)
    # Separate greedy proof of the optimal length via the longest possible first group.
    g=[];start=0
    while start<n:
        end=start+1
        while end<n and possible(start,end+1)is not None:end+=1
        rates=possible(start,end);parts=segments(start,end)
        item={key:witness(t,rates[key])for key,t in parts.items()}
        g.append(dict(first=start+1,last=end,parameters=item))
        start=end
    need(len(g)==d[-1],'greedy and DP')
    @lru_cache(None)
    def collect(j):
        if j==0:return set(),set()
        allsets=[];anyset=set()
        for i in prev[j]:
            required,available=collect(i);edge={i} if i else set()
            allsets.append(edge|required);anyset|=edge|available
        return set.intersection(*allsets),anyset
    compulsory,union=collect(n)
    return dict(minimum=d[-1],optimal_partitions=counts[-1],required_cuts_after=sorted(compulsory),
         possible_cuts_after=sorted(union),shared_segment_rate=shared_rate,greedy_witness=g,prefix_minima=d)
def compute():
    import verify
    verified,rows=verify.compute()
    need((D/'verified.json').read_bytes()==verified and (D/'windows.csv').read_bytes()==rows,'original verified data')
    t=read(rows)
    out={}
    for name,material in [('activation',{key:[r for i,r in enumerate(stream)if i==0 or r[0]!=stream[i-1][0]]for key,stream in t.items()}),('all_explicit',t)]:
        opts={k:solve({k:trace},False)for k,trace in material.items()}
        opts['common_partition']=solve(material,False)
        opts['common_partition_and_rate']=solve(material,True)
        need(max(opts[k]['minimum']for k in t)<=opts['common_partition']['minimum']<=opts['common_partition_and_rate']['minimum'],'constraint nesting')
        out[name]=opts
    for k in out['activation']:need(out['activation'][k]['minimum']<=out['all_explicit'][k]['minimum'],'activation subset')
    doc=dict(table_sha256=hashlib.sha256(rows).hexdigest(),cases=out,continuous_sampling_relaxation=True,production_calibration=False)
    return (json.dumps(doc,sort_keys=True,indent=1)+'\n').encode()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--write',action='store_true');a=p.parse_args()
    b=compute();file=D/'segments.json'
    if a.write:file.write_bytes(b)
    need(file.read_bytes()==b,'segmentation receipt')
    for kind,cases in json.loads(b)['cases'].items():
        print(kind,[(k,v['minimum'],v['optimal_partitions'],len(v['required_cuts_after']))for k,v in cases.items()])
    print('PASS',hashlib.sha256(b).hexdigest())
