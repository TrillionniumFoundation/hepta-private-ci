"""An independent objective expansion and a supporting-price test, including a tie."""
from fill_opt import Fill,account,C,require,STYLES
from fill_price import test as price_check
from test_forward import create
import numpy as np


def run():
    q,w,_,g,d=create()
    largest=0.
    checked=0
    rng=np.random.default_rng(61)
    for view in ('phase','shock4'):
        for eta in (0.,.5):
            for risk in ('neutral','fixed'):
                values={}
                for mode in STYLES:
                    t=Fill(q,w,g,view,eta,risk,mode)
                    x=t.project(rng.random(t.d))
                    a,b=t.extract(x)
                    metrics,_=account(t,a,b)
                    ys=[]
                    weights=[]
                    for j,frac,cont,p in t.events:
                        for r,group in enumerate(g):
                            i=0 if view=='shock4' or mode=='single' else group//2
                            k=dict(single=0,preset=i,confirmed=2*i+j,cue=group,
                                   full=2*group+j)[mode]
                            u=x[:4*t.na].reshape(t.na,4)[i]*frac
                            v=x[4*t.na:].reshape(t.nb,4)[k]*cont
                            residual=d[r,:,2]+u[:,None]*d[r,:,0]+v[:,None]*d[r,:,1]
                            quality=1-np.square(residual).mean(1)
                            ys.append(quality.sum()/8+quality.min()/2-(cont+C@(u+v)/16)/256)
                            weights.append(p*w[r])
                    expected=np.array(weights)@ys if risk=='neutral' else -np.log(
                              np.array(weights)@np.exp(-np.array(ys)))
                    require(abs(expected-t.assess(x)[0])<1.e-12 and
                            abs(expected-metrics['mean' if risk=='neutral' else 'ce'])<1.e-12,
                            'accounting')
                    if view=='phase' and eta==.5 and risk=='fixed':
                        opt,r=t.fit()
                        require(r['gap']<1.e-7,'global')
                        values[mode]=r['value']
                        if mode=='full':
                            results=price_check(t,opt)
                            largest=max(largest,results['gaps'])
                            require(results['gaps']<1.e-8 and results['maximum']<1.e-4,'price')
                    checked+=1
                if values:
                    require(values['full']>=max(values['confirmed'],values['cue']) and
                       min(values['confirmed'],values['cue'])>=values['preset']>=values['single'],
                       'information ordering')
    print(checked,largest)


if __name__=='__main__':
    run()
