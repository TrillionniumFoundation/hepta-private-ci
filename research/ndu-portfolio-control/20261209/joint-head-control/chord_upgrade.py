"""Reuse verified partitions and price small gain intervals with locally attainable utility chords."""
from functools import lru_cache
import heapq
import json
from pathlib import Path
import sys
import numpy as np
from cap_certificate import pos_sum,probs
from intervals import down,up
from model import Model
from constrained_search import Law
from segment_proof import Regional,reference


def chord(m,stop,stop_hi):
    low=down(pos_sum(stop[m.pad]*m.mask,1,False)/m.count)
    high=up(pos_sum(stop_hi[m.pad]*m.mask,1,True)/m.count)
    slopes={};offset={}
    for depth in (2,1,0):
        ix=m.depths[depth];n=m.count[ix,None]
        def expectation(values,rd):
            pair=np.where(m.child_n[ix]>0,rd(values[m.child[ix]]*m.child_n[ix]),0.)
            return rd(rd(pair[:,:,0]+pair[:,:,1])/n)
        l=expectation(low,down);u=expectation(high,up)
        slope=down(1/up(up(1+up(l/16))*up(1+up(u/16))))
        slopes[depth]=slope
        offset[depth]=down(down(down(l*u)*slope)/16)
        low[ix]=np.minimum(low[ix],down(l/up(1+up(l/16))).min(1))
        high[ix]=np.maximum(high[ix],up(u/down(1+down(u/16))).max(1))
    alpha=np.ones(len(low));beta=np.zeros(len(low))
    for depth in (0,1,2):
        ix=m.depths[depth];a=down(alpha[ix,None]*slopes[depth])
        b=down(beta[ix,None]+down(alpha[ix,None]*offset[depth]))
        for bit in (0,1):
            used=m.child_n[ix,:,bit]>0;ch=m.child[ix,:,bit][used];alpha[ch]=a[used];beta[ch]=b[used]
    price=np.empty_like(stop)
    for col in range(16):
        used=m.mask[:,col].astype(bool);atom=m.pad[used,col]
        price[atom]=down(down(alpha[used]*stop[atom])+beta[used])
    return price


class PricedChord(Regional):
    @lru_cache(maxsize=32)
    def transport(self,s):
        variance=[]
        for z in self.z:
            l,u=probs(z,s);center=(z*l).sum(1)
            delta=up(abs(z-center[:,None])+2*np.finfo(float).eps*(abs(z)+abs(center[:,None])))
            variance.append(pos_sum(up(u*up(delta*delta)),1,True))
        lo=self.m.stopped(s,s,False);hi=self.m.stopped(s,s,True)
        simple_upper=up(hi/down(1+down(self.depth*hi)))
        cost=chord(self.m,lo,hi)
        priced=down(cost+down(self.values(s)[0]-simple_upper))
        return variance,cost,priced


def main(t,out):
    out.mkdir(exist_ok=False)
    p=t/'joint-head-control-v1';folder=p/'cap-search-source-v1/fit'
    search=json.loads((folder/'RESULT.json').read_bytes());gains=np.array(search['gains'])
    m=Model(t/'run',p/'decoder-coordinates-v2','fit');law=Law(t,'fit')
    for cap in ('0.65','0.7'):
        prior=json.loads((p/'regional-cap-certificates-v1/results'/(cap+'.json')).read_bytes())
        ceiling=prior['global_W_upper']
        past=[tuple(x) for r in prior['intervals'] for x in r['partition']]
        fixed=[x for x in past if x[0]>=ceiling-5e-6]
        groups={}
        for val,l,u in past:
            if val>=ceiling-5e-6:continue
            s=float(gains[np.argmin(abs(gains-(l+u)/2))])
            groups.setdefault(s,[]).append((val,l,u))
        updated=[];refs=[]
        for s,cells in sorted(groups.items()):
            pi,eta,kind=reference(law,folder,s,cap)
            cert=PricedChord(m,s,pi,float(cap),eta)
            def interval(l,u,prev):return (max(prev,cert.bound(l,u)),l,u)
            local=[]
            for prev,l,u in cells:
                q=[interval(l,u,prev)]
                for k in range(2):
                    if q[0][0]>=ceiling-5e-6:break
                    lb,a,b=heapq.heappop(q);mid=(a+b)/2
                    for x,y in ((a,mid),(mid,b)):heapq.heappush(q,interval(x,y,lb))
                local.extend(q)
            updated+=local;refs.append({'gain':s,'eta':eta,'kind':kind,'pieces':len(local)})
            cert.transport.cache_clear();cert.values.cache_clear()
            print(cap,s,len(local),min(x[0] for x in local),flush=True)
        all_boxes=sorted(fixed+updated,key=lambda x:x[1]);assert all_boxes[0][1]==.5 and all_boxes[-1][2]==2
        assert all(a[2]==b[1] for a,b in zip(all_boxes,all_boxes[1:]))
        lb=max(prior['global_W_lower'],min(x[0] for x in all_boxes))
        v={'upper':ceiling,'lower':lb,'inverse_gap':float(up(ceiling-lb)),'refs':refs,'partition':all_boxes}
        (out/(cap+'.json')).write_text(json.dumps(v,indent=2)+'\n');print('whole',cap,lb,v['inverse_gap'],flush=True)


if __name__=='__main__':main(*(Path(v) for v in sys.argv[1:]))
