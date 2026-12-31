"""An exact lower bound on a common tolerance, further constrained by the old screens."""
from pathlib import Path
import sys,json
from functools import lru_cache
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_release import m,ALL,need,f,RATE
from r10_load import receipt,DATA
def main():
    z=receipt()['results']
    @lru_cache(None)
    def score(k,tag,rate):
        law=ALL[k]
        name=law[0]
        q=m.evaluate(z[name][tag],law,rate)
        cap=100 if tag=='original'else 1000
        goal=50000000 if cap==100 and name in ('static','long')else 0
        return dict(rate=rate,pass_all=q['net']>goal and q['old']>cap*q['damage'],
                  net=q['net'],conditional=q['conditional'],orders=q['orders'])
    def grade(keys):
        def ok(t):return all(score(i,k,t)['pass_all']for i,k in keys)
        lo=RATE;hi=500
        need(ok(lo),'accepted')
        while hi>lo+1:
            mid=(lo+hi)//2
            if ok(mid):lo=mid
            else:hi=mid
        return dict(radius=lo,miss=[ALL[i][0]+'/'+k for i,k in keys if not score(i,k,hi)['pass_all']],
            lower_net=min(score(i,k,lo)['net']for i,k in keys))
    orig=[(i,'original')for i in range(6)]
    triple=orig+[(i,t)for i in range(6)for t in ('predecessor','vs_r6')]
    full=triple+[(i,'predecessor')for i in range(6,32)]
    extended=full+[(i,'vs_r6')for i in range(6,16)if i!=13]
    info={k:grade(v)for k,v in [('original',orig),('six',triple),('plus_previous',full),('joint',extended)]}
    caps=[]
    for j,i in enumerate(f.SHORT):
        u=z[ALL[i][0]]
        caps.append(u['linear']['margin']//[520,970,670,830][j])
        if j:caps.append(u['original']['net'][0]//[1,1810,1030,1710][j])
    info['linear']=min(caps)
    bounds={}
    for k in [64,96,128,None]:
        rows=[z[l[0]]['predecessor'] for l in ALL if l[1]==k or k is None]
        gl=min(u['net_floor']for u in rows)
        margin=min(u['old_floor']-1000*u['loss_ceiling']for u in rows)
        def limit(x,t):return (x*m.S-1)//(x+t*m.S)
        bounds[str(k)]=dict(gain=gl,margin=margin,
                arbitrary_ppb=min(limit(gl,1),limit(margin,999)))
    return dict(lock=DATA,certified=info,mixture=bounds)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
