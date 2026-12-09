"""Regional RKHS certificates with a variance bound for the complete exponential-family head."""
from functools import lru_cache
import heapq
import json
from pathlib import Path
import sys
import numpy as np
from cap_certificate import Certificate,price_min,probs,pos_sum
from intervals import exp_point,up,down
from model import Model
from constrained_search import Law,Relax


class Regional(Certificate):
    @lru_cache(maxsize=36)
    def transport(self,s):
        variance=[]
        for z in self.z:
            lo,hi=probs(z,s)
            # Any finite centering real is valid in E[(Z-c)^2] >= Var(Z).
            center=(z*lo).sum(1)
            delta=up(abs(z-center[:,None])+2*np.finfo(float).eps*(abs(z)+abs(center[:,None])))
            variance.append(pos_sum(up(hi*up(delta*delta)),1,True))
        stop=self.m.stopped(s,s,False)
        independent=down(stop/up(1+up(self.depth*stop)))
        return variance,independent,self.values(s)[0]

    def bound(self,a,b):
        l,r=self.transport(a),self.transport(b)
        var=np.zeros(len(self.z[0]))
        for j,z in enumerate(self.z):
            h=up(z.max(1)-z.min(1))
            factor=exp_point(up((b-a)*h))[1]
            var=up(var+up(factor*np.minimum(l[0][j],r[0][j])))
        span=up(self.m.stophi.max(2).ravel()-self.m.stoplo.min(2).ravel())
        # Jensen gives a linear terminal minorant g^(D)(E Z) for any policy.
        # Score variance controls curvature of expectations in the tilted head.
        q=up(span+up(up(self.depth*span**2)/2))
        c0=up(q*var*(1+1e-12)+1e-14)
        c1=up(up(q+4*self.eta)*var*(1+1e-12)+1e-14)
        scale=up((b-a)**2/8)
        unbiased=min(price_min(self.m,down(e[1]-up(c0*scale))) for e in (l,r))
        priced=min(price_min(self.m,down(e[2]-up(c1*scale))) for e in (l,r))
        return max(unbiased,float(down(priced+down(self.eta*self.constant))))


def reference(law,folder,s,cap):
    row=json.loads((folder/f'{s:.12f}.json').read_bytes())
    if cap in row['caps']:
        best=row['caps'][cap]
        return best['policy'],best['eta'],'cap-feasible probe'
    m=law.m;rel=Relax(law,s)
    start=np.arange(m.N)*rel.nwords
    def risk(j):
        ids=start+j
        return 1-2*rel.target[ids].mean()+rel.K[np.ix_(ids,ids)].mean()
    j=min(range(156),key=risk);rel.register((j,)*m.N)
    rel.register(rel.lmo(rel.loss.ravel())[1])
    initial=np.zeros(len(rel.ids));initial[0]=1
    w,_=rel.search(initial,limit=90)
    pi,_=rel.strategy(w)
    return {json.dumps(h,separators=(',',':')):r for h,r in pi.items()},4.,'minimum-risk probe'


def main(t,out):
    out.mkdir(exist_ok=False);p=t/'joint-head-control-v1';src=p/'cap-search-source-v1/fit'
    fit=json.loads((src/'RESULT.json').read_bytes())
    m=Model(t/'run',p/'decoder-coordinates-v2','fit')
    law=Law(t,'fit');anchors=np.array(fit['gains']);edges=np.linspace(.5,2.,9)
    for key in ('0.65','0.7'):
        prior=json.loads((p/'continuous-cap-proof-v1/results'/(key+'.json')).read_bytes())
        best=prior['primal']['W'][1];rows=[]
        for i,(a,b) in enumerate(zip(edges[:-1],edges[1:])):
            s=float(anchors[np.argmin(abs(anchors-(a+b)/2))]);pi,eta,kind=reference(law,src,s,key)
            cert=Regional(m,s,pi,float(key),eta);q=[(cert.bound(a,b),a,b)]
            for k in range(48):
                if q[0][0]>=best-8e-6:break
                _,l,u=heapq.heappop(q);c=(l+u)/2
                for x,y in ((l,c),(c,u)):heapq.heappush(q,(cert.bound(x,y),x,y))
            row={'interval':[a,b],'support_gain':s,'price':eta,'reference':kind,'lower':q[0][0],'partition':sorted(q)}
            rows.append(row);cert.transport.cache_clear();cert.values.cache_clear()
            print(key,i,s,len(q),row['lower'],flush=True)
        lb=max(prior['continuous_gain_and_all_history_bound']['global_W_lower'],min(x['lower'] for x in rows))
        output={'global_W_lower':lb,'global_W_upper':best,'inverse_gap':float(up(best-lb)),'intervals':rows}
        (out/(key+'.json')).write_text(json.dumps(output,indent=2)+'\n')
        print('global',key,lb,up(best-lb),flush=True)


if __name__=='__main__':main(*(Path(v) for v in sys.argv[1:]))
