"""Fast checks of counterexamples, transfer identities and saved experiments."""
import sys
sys.dont_write_bytecode=True
from construct import np,arc,HERE,blocks,bottom,decode
import json


def limits():
    rng=np.random.default_rng(5281)
    d,h=4,3
    p=dict(series_win=rng.normal(size=(d,h)),series_b=rng.normal(size=h),
           series_w=rng.normal(size=(h,h)),win=rng.normal(size=(h,h)),
           b=rng.normal(size=h),w=rng.normal(size=(h,h)),out=rng.normal(size=(2*h,d)),
           bias=np.zeros(d))
    # A deficient first-token projection maps two opposite unit-cube
    # boundary points to the same input current.
    a=np.linalg.svd(p["series_win"].T,full_matrices=True)[2][-1]
    a=a/np.max(abs(a))
    pair=np.stack([a,-a])
    z=arc.network(p,"series",pair[:,None,:],"arc")[0]
    deficit=float(abs(z-pair).max())
    assert np.max(abs(z[0]-z[1]))<1e-12 and deficit>=1.-1.e-12

    # Reset both layers before each token. Mean + last is insensitive
    # to swapping the first two tokens of a three-token sequence.
    x=rng.uniform(-1,1,(1,3,d))
    x[0,0,0],x[0,1,0]=1.,-1.
    x=np.concatenate((x,x[:,[1,0,2],:]))
    low={k:p["series_"+k] for k in ("win","w","b")}
    m=arc.layer(x.reshape(-1,1,d),low,"arc")[0]
    final=decode(arc.layer(decode(m),p,"arc")[0]).reshape(2,3,h)
    out=np.column_stack((final.mean(1),final[:,-1]))@p["out"]
    np.testing.assert_allclose(out[0],out[1],rtol=0,atol=1.e-12)

    # With zero hidden biases, zero is an exact fixed point.
    p.update(series_b=np.zeros(h),b=np.zeros(h))
    zero=[arc.network(p,"series",np.zeros((1,t,d)),"arc")[0] for t in (1,2,4,8)]
    assert max(abs(v).max() for v in zero)<1e-12
    return dict(first_input_rank=int(np.linalg.matrix_rank(p["series_win"])),
                antipodal_difference=float(abs(z[0]-z[1]).max()),
                identity_max_error=deficit,reset_permutation_difference=float(abs(out[0]-out[1]).max()),
                zero_max=float(max(abs(v).max() for v in zero)))


def linearization():
    T=5
    X=np.random.default_rng(448).uniform(-1,1,(71,T,2))
    lag=np.zeros((len(X),T,2,T))
    for j in range(T):
        lag[:,j,:,:j+1]=X[:,:j+1][:,::-1].transpose(0,2,1)
    data=[]
    for delta in (1e-2,1e-3,1e-4,1e-5):
        p,R,C=bottom(T,2,delta)
        z=decode(arc.layer(X,p,"arc")[0])
        pred=z[:,:,:2*T].reshape(lag.shape)@R.T
        clock=z[:,:,2*T:]@C
        assert np.max(abs(clock-np.eye(T)))<1.e-10
        data.append(float(np.max(abs(pred-lag))))
    assert np.all(np.diff(data)<0)
    for t in (1,3,5,8,16):
        blocks(t)
    return data


def read(name):
    return json.loads((HERE/name).read_text())


if __name__=="__main__":
    assert hasattr(arc,"EXACT_REST")
    result=dict(limits=limits(),memory_errors=linearization())
    for r in read("delayed.json")["runs"]:
        assert max(r["max_fp64"],r["exact_flag_error"])<r["total_bound"]
    for r in read("assess.json"):
        assert r["source_max_difference"]<1.e-8
    for r in read("edit.json"):
        assert r["rank"]==1
        if r["compensate"]:
            assert max(r["errors"])<1.e-4
    assert max(read("bernstein.json")["expansion_errors"])<1.e-12
    print(result)
    (HERE/"check.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
