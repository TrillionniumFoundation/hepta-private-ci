"""Global real-arithmetic sensitivity for the paired speech child. Exact rational upper envelopes."""
from fractions import Fraction as F
import math, json
import numpy as np
from six_child import read
from six_field import encoded_child,child

def sharp(m,C):
    # R^2 = C (1-s) (1+c*s)^2 at the optimal physical radius.
    c=(math.sqrt(m)-1)/2
    s=max(0.,(2*c-1)/(3*c))
    normal=math.sqrt(C*(1-s))
    angle=np.array([(1.-1./math.sqrt(m))*.5,(1.+1./math.sqrt(m))*.5])
    u=np.r_[np.sqrt(s*angle[0]),np.full(m-1,np.sqrt(s*angle[1]/(m-1)))]
    jac=normal*(np.eye(m)-np.outer(u,u))
    return normal*(1+c*s),float(abs(jac[0]).sum())

def certify():
    # m=31 variables plus fixed .75, variance divisor 32; 64 independent in the unrestricted model.
    assert F(5568,1000)**2>31
    c=F(4568,2000)
    s=(2*c-1)/(3*c)
    C=F(32)/(F(9,16)+F(32,10**6))
    R2=C*(1-s)*(1+c*s)**2
    R=F(1145,100)
    assert R2<R**2
    k=F(1061,1000)
    assert k*k>F(9,8)
    # Uniform all-prefix layer bounds, per unit of actual stored bias displacement.
    M=F(3,2)
    d0=M
    d1=M*(1+R*k*d0/4)
    feature=2*k*(d0+d1)
    rf,rf_test=sharp(64,1.e6)
    rp,rp_test=sharp(31,float(C))
    assert abs(rf-rf_test)<1.e-10 and abs(rp-rp_test)<1.e-10 and rp<float(R)
    return dict(full_R=rf,full_row=rf_test,paired_R=rp,paired_row=rp_test,R_upper=str(R),
       K_upper=str(k),s_upper_optimizer=str(s),R_squared_envelope=str(R2),
       bias0_factor=str(d0),bias1_factor=str(d1),pre_storage_feature_factor=str(feature))

def check(p,raw):
    target=read(p,raw)
    assert all(np.array_equal(target[k],v)for k,v in child(p).items())
    rng=np.random.default_rng(20261231)
    n=12;t=144
    port=rng.uniform(-1,1,(n,t,32));port[:,:,0]=0
    port[0]=0;port[1,:,1:]=1.;port[2,:,1:]=-1.
    port[3,:,:]=0;port[3,:,1]=(-1.)**np.arange(t)
    def effect(c):
        a=encoded_child(c,port)
        b=encoded_child(c,port[:,::-1])[:,::-1]
        return a-b
    base=effect(target);before=effect(p)
    cert=certify();probes=[]
    for bits in (10,14,18,22):
        other={k:v.copy()for k,v in target.items()}
        changes=[]
        for i in range(2):
            key='blocks.%d.drive.bias'%i
            previous=target[key]
            other[key]=(previous+rng.choice([-1.,1.],64)*2.**(-bits)).astype('<f4').astype(float)
            changes.append(float(abs(other[key]-previous).max()))
        bound=float(F(cert['pre_storage_feature_factor']))*max(changes)
        v=effect(other)
        observed=float(abs(v-base).max())
        assert 0.<observed<bound
        stored=float(abs(v.astype('<f4').astype(float)-base.astype('<f4')).max())
        probes.append(dict(bits=bits,actual_bias=changes,real_envelope=bound,observed_f64=observed,observed_f32=stored))
    assert all(np.array_equal(target[k],v)for k,v in child(p).items())
    assert np.array_equal(before,effect(p))
    return dict(seed=20261231,shape=port.shape,certificate=cert,probes=probes,parent_unchanged=True)
