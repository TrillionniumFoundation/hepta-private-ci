"""Binary coefficient replay, independent off-grid controls, and loss under rounding."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from timing import table,sha,need,output,sample

def pack(data):
    T,h=data
    return T.astype("<f4").tobytes()+h.astype("<f8").tobytes()

def restore(raw,pin):
    import numpy as np
    need(type(raw) is bytes and len(raw)==8216,"length")
    need(sha(raw[:8200])==pin["weights"] and sha(raw[8200:])==pin["intercept"],"version")
    return (np.frombuffer(raw,"<f4",2050).reshape(1025,2),
            np.frombuffer(raw,"<f8",2,8200))

def check():
    import numpy as np
    from stem import advance
    pin=json.loads((D/"DENSE.json").read_bytes())
    binary=pack(table())
    b=binary
    data=restore(binary,pin)
    rejected=0
    for w in (b[:-1],b+b"x",bytes([b[0]^1])+b[1:],b[:-1]+bytes([b[-1]^1])):
        try:restore(w,pin)
        except ValueError:rejected+=1
    for invalid in [-.001,8.000001,np.nan,np.inf]:
        try:sample(data[0],np.asarray([invalid]))
        except ValueError:rejected+=1
    need(rejected==8)
    # Every midpoint of the fixed grid, including inputs with no natural source identity.
    t=(np.arange(1024)+.5)/128
    B,A=np.array([[0.,0.],[0.,1.],[1.,0.],[1.,1.],[.375,.5],[.62,.74]]).T
    prior=advance(np.zeros_like(B),B,A,.35)[0]
    states=np.array([advance(np.zeros_like(B),B,A,dt) for dt in t])
    bcur,acur=states[:,0],states[:,1]
    stats={}
    for k in ("full","f32","q24","q16"):
        def cast(v):
            if k=="f32":return v.astype("f4").astype("f8")
            if k in ("q24","q16"):
                scale=1<<int(k[1:])
                return np.rint(v*scale)/scale
            return v
        b,a=cast(bcur),cast(acur)
        T,(p,q)=data
        v,z=sample(T,t[:,None])
        y=p+v*(b-p)+z*(a-q)
        encoded=output("table",data,t[:,None],b,a)
        need(np.array_equal(encoded,y.astype("f4")))
        err=abs(y-prior)
        stats[k]=dict(maximum_absolute_state_error=float(err.max()),
                      max_after_cast_to_f32=float(abs(encoded-prior).max()),
                      close_1e_4=int((err<=1.e-4).sum()))
    limit=json.loads((D/"BOUNDS.json").read_bytes())["ideal"]["table_b_error_upper"]
    need(stats["full"]["maximum_absolute_state_error"]<=limit)
    need(len(binary)==8216)
    return dict(binary_payload_bytes=len(binary),payload=sha(binary),rejected=rejected,states=B.size,
                midpoints=t.size,measurements=int(B.size*t.size),results=stats)

if __name__=="__main__":
    sys.path.insert(0,str(Path(sys.argv[1]).resolve()/"np"))
    print(json.dumps(check(),sort_keys=True,indent=2,allow_nan=False))
