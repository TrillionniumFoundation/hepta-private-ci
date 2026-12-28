"""Non-training acceptance tests for the continuous boundary encoder."""
import json
import numpy as np
from .kernel import forward,backward,flow,inverse,terms,BASE,CENTER,EPS,DT,write
from theory.contact import contact_channels

def verify():
    rng=np.random.default_rng(220314)
    errors={}
    s=rng.uniform(-2,2,30001)
    a,r,ax,rx=contact_channels(BASE,s+CENTER)
    exact=1+.7*a/(1+a),r,.7*ax/(1+a)**2,rx
    for key,src,want in zip(['k','r','kx','rx'],terms(s,'hx',1),exact):
        errors[key]=float(np.max(abs(src-want)))
    assert max(errors.values()) < 2.e-6
    y=rng.normal(0,.15,(7,13,6))
    x=rng.normal(0,.55,(7,13,5))
    target=np.eye(4)[[0,2,1,2,1,3,1]]-.25
    for mode in ['hx','no_call','no_risk','leak','poly']:
        d=inverse(y,mode,1.5)
        recovered=flow(d,mode,1.5)[0]
        err=np.max(abs(recovered-y))
        assert err < 1.e-12
        errors[mode+'_inverse']=float(err)
        for pool in ('stats','flat'):
            ws=write(x,target,mode,1.5,pool,47,width=9)
            p,c=forward(x,ws,mode,1.5,pool)
            gradient,dx=backward(ws,c,p-target,pool)
            checks=[]
            # Input, two hidden matrices, output matrix, and joint perturbations.
            for group in range(5):
                ds=[rng.normal(size=v.shape)*(i==group or group==4) for i,v in enumerate([x]+ws)]
                ds=[d/max(1,np.linalg.norm(d)) for d in ds]
                def obj(t):
                    f=[v+d*t for v,d in zip([x]+ws,ds)]
                    z=forward(f[0],f[1:],mode,1.5,pool)[0]
                    return .5*((z-target)**2).sum()
                ana=sum((w*d).sum()for w,d in zip([dx]+gradient,ds))
                h=1.e-5
                num=(obj(-2*h)-8*obj(-h)+8*obj(h)-obj(2*h))/(12*h)
                checks.append(abs(num-ana)/max(1,abs(ana)))
            assert max(checks)<1.e-6,checks
            errors[mode+'_'+pool+'_bptt']=float(max(checks))
    return errors

if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
