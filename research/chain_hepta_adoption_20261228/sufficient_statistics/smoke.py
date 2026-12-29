"""Small deterministic test of the public-data merge contract."""
import numpy as np
import merge306 as m

def main():
    rng=np.random.default_rng(306)
    x=rng.normal(size=(19,125,9))
    y=np.arange(19)
    p=np.arange(19)
    groups=np.split(p,[2,8,13])
    raw=m.combine([m.parse_raw(m.raw_packet(x[k])) for k in groups],m.merge_raw)
    h=m.norm_bytes(raw)
    a=np.frombuffer(h,'<f8')
    np.testing.assert_allclose(a,np.r_[x.mean((0,1)),x.std((0,1))],rtol=0,atol=1e-12)
    f=m.design(m.normalize(x,h),'F')
    f[:,2]=1
    packets=[m.parse_feature(m.feature_packet(f[k],y[k]))for k in groups]
    g=m.combine(packets,m.merge_feature)
    w,b,e=m.solve(g)
    v,c=m.affine(m.fit(f,y,'F',19))
    np.testing.assert_allclose(f@v+c,f@w+b,atol=1e-9,rtol=0)
    m.need(e<1e-8,'residual')
    print("PASS raw, affine, uneven groups, one constant coordinate")
if __name__=='__main__':main()
