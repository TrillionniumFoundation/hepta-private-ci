"""Secondary transform and routing checks using direct finite sums, never labels."""
from pathlib import Path
import itertools,json,math,sys
import numpy as np
import repair
from package_head import receiver
from waveform import need,pin

time=np.arange(200,dtype='f8')
freq=np.arange(4,129,dtype='f8')
basis=np.exp((-2j*np.pi/256)*time[:,None]*freq)
basis*=.5*(1-np.cos((2*np.pi/199)*time[:,None]))


def alternate(w):
    x=w.astype('f8')
    x=x-np.sum(x)/len(x)
    n=math.ceil((len(x)-200)/80)+1
    v=np.append(x,np.zeros(200+80*(n-1)-len(x)))
    frames=v[np.arange(n)[:,None]*80+np.arange(200)]
    raw=frames@basis
    a=raw.real*raw.real+raw.imag*raw.imag
    total=a.sum(1)
    hi=a[:,freq>=84].sum(1)
    core=a[:,(freq>=7)&(freq<=44)].sum(1)
    peak=max(1.e-12,total.max())
    m=max(1.e-12*peak,core.max())
    pos=np.flatnonzero(100*core>=8*m)
    if not len(pos):return np.zeros(3)
    signal=core[pos[0]:pos[-1]+1]
    saturated=math.fsum(min(10*x,m)for x in signal)/m
    area=math.fsum(signal)/m
    first=max(0,pos[0]-20)
    mask=[(5000*hi[i]>peak and 100*hi[i]>45*(total[i]+peak*1.e-12))
          for i in range(first,pos[0])]
    run=max((sum(1 for _ in g)for val,g in itertools.groupby(mask)if val),default=0)
    return np.array([saturated,run,area])


def count_rule(scores,first,d):
    s=scores
    unique=(s[:,6]>np.max(np.delete(s,6,axis=1),axis=1))
    earlier=(s>s[:,8:9]).sum(1)+(s[:,:8]==s[:,8:9]).sum(1)
    swap=unique&(earlier<=2)&(s[:,6]-s[:,8]<=.15)
    swap&=(first[:,0]>=12)&(first[:,1]<3)&(first[:,2]>=8.5)
    y=s.argmax(1)
    accepted=d.copy()
    y[swap]=8
    accepted[swap&(accepted>=0)]=8
    return np.column_stack((y,accepted,swap)).astype('i1')


def probe(signals):
    cfg=receiver('native').fields
    actual=np.stack([repair.observe(w,cfg)for w in signals])[:,[0,1,5]]
    direct=np.stack([alternate(w)for w in signals])
    err=np.max(abs(actual-direct),axis=0)
    checks=((actual>=np.array([12,3,8.5]))!=(direct>=np.array([12,3,8.5])))
    return direct,dict(n=len(signals),max_err=err.tolist(),changed=checks.sum(0).tolist())


def synthetic():
    t=np.arange(4400,dtype=float)/8000
    out=[]
    for onset in ('none','before','after','low'):
        for extent in (.08,.135,.2):
            start=.2
            x=np.where((t>=start)&(t<start+extent),np.sin(2*np.pi*450*t),0.)
            if onset!='none':
                mark=.42 if onset=='after'else .06
                hz=2100 if onset=='low'else 3300
                x+=np.where((t>=mark)&(t<mark+.07),.2*np.sin(2*np.pi*hz*t),0.)
            out.append(np.rint(x*10000).astype('<i2'))
    d,summary=probe(out)
    z=np.zeros((12,10))
    z[:,6],z[:,8]=.6,.5
    b=count_rule(z,d,np.full(12,6))
    summary.update(selector=b[:,2].tolist(),observed=np.round(d,4).tolist())
    return summary


def check(raw,results):
    import new_material as src
    import offer_ready as offer
    src.verify()
    rows,_,origin=offer.collect(raw)
    saved=json.loads((results/'PREDICT.json').read_bytes())
    need(all(origin[k]==saved[k]for k in origin))
    out={'controls':synthetic()}
    for key in ('clean','noise','padding','faster','slower'):
        w=offer.altered(rows,key)
        e,res=probe(w)
        res['matching']=0
        for head in ('native','small'):
            z,d,_=receiver(head).reader.score(w)
            book=count_rule(z,e,d)
            need(pin(book.tobytes())==saved['predictions'][key+'_'+head+'_main'])
            res['matching']+=len(w)
        out[key]=res
    return out


if __name__=='__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
