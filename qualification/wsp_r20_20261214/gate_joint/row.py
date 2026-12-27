"""Outward rational logit-to-moment bands. Cover the two parent-centred weight balls."""
from dual import *
from envelope import F, vector, length, mean, direction, R1, R, TOL
def bands(c,d):
    a=c.a
    p=softmax(a.zp,axis=1)
    H,Z,S=map(vector,(a.H,a.Z,a.S))
    n=length(vector(a.w[:4]))+F(2,1<<22)
    assert n<F(61,10000)
    m=np.zeros((360,2),'i8')
    for i,idx in enumerate(d['Y_ix']):
        if 80<=idx<120:continue
        ps=[F(float(t)) for t in p[i]]
        row=[v/sum(ps) for v in ps]
        _,h=mean(H[i],row)
        z0,z=mean(Z[i],row)
        _,s=mean(S[i],row)
        err=[TOL+(n+R)*R1*(F(5,4)*t+F(4,5)*z0*u) for t,u in zip(z,s)]
        shift=[v+R*t for t,v in zip(h,err)]
        assert max(shift)<F(1,8)
        rem=[e+t*t/(2*(1-t)) for e,t in zip(err,shift)]
        den=1-sum(t*b for t,b in zip(row,err))
        assert den>0
        for k,f in enumerate(([-4,-4,-2,0,2,4,4],[0,0,1,1,1,0,0])):
            u=sum(t*b for t,b in zip(row,f))
            q=[t*(b-u) for t,b in zip(row,f)]
            assert sum(q)==0
            bound=(R*direction(H[i],q)+sum(abs(t)*b for t,b in zip(q,rem)))/den
            assert bound*96 < (8,1)[k]
            m[idx,k]=-(-bound*K).__floor__()
    return np.concatenate((m[d['Y_ix'][:79]],m[120:]))
