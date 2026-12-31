"""Exact finite-domain HIA controls and synthetic equal-code witnesses. No corpus read."""
import argparse, hashlib, json, os, pathlib, runpy
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent


def check(x):
    if not x:
        raise ValueError("event witness")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pair_lattice(h,rank,t):
    # Every integer within the centered midrank bounds is achievable by tying.
    radius = t-1
    for r in range(-radius,radius+1):
        x = np.zeros(t)
        x[1:1+abs(r)] = -np.sign(r)
        check(rank(x)[0]==r)
    diff = np.arange(-2*radius,2*radius+1,dtype=np.int64)
    plus = np.clip(diff,-radius,radius)
    minus = plus-diff
    check(np.max(np.abs(minus))<=radius)
    l,r = np.meshgrid(plus,plus)
    a,b = np.meshgrid(minus,minus)
    value = h.contrast(l.ravel(),a.ravel(),r.ravel(),b.ravel()).reshape(l.shape)
    check(np.array_equal(value,4*np.outer(diff,diff)))
    check(value[::-1].tolist()==(-value).tolist() and value[:,::-1].tolist()==(-value).tolist())
    return dict(bins=t,states=len(diff),checked=value.size,largest=int(np.max(np.abs(value))),
                ties=int((value==0).sum()),max_accumulator=t*int(np.max(np.abs(value))))


def pooled(x):
    check(x.shape==(2,12,28,28))
    return x.reshape(2,4,3,2,14,2,14).mean((2,4,6)).reshape(2,4,4)


def witness(z,h):
    # Pure numeric tensors. The two disjoint lower-patch sums cancel exactly.
    activity = np.array([[2,8,14,20],[20,14,8,2]],np.int16)
    source = np.full((2,12,28,28),128,np.int16)
    v = np.repeat(activity,3,axis=1)[:,:,None,None]
    source[:,:,18:20,12:16] -= v
    source[:,:,21:23,12:16] += v
    level = pooled(source)
    check(np.all(level==128) and np.any(source[0]!=source[1]))
    signal = 128-source[:,:,18:20,12:16].mean((2,3)).reshape(2,4,3).mean(2)
    check(np.array_equal(signal,activity))
    # The acoustic target remains different, so swapping which stream
    # belongs to which episode cannot be detected from the pooled video.
    hand = level@np.array([1.,1.,-1.,-1.])
    rank = z["rank"]
    def test(v):
        return h.measure(rank(v[0]),rank(v[1]),rank(activity[0]),rank(activity[1]))
    check(test(signal)==1 and test(signal[::-1])==0 and test(hand)==test(hand[::-1])==.5)
    # Separate non-injectivity of three-frame pooling and frequency averaging.
    clock = np.broadcast_to(np.tile([2,5,11],4)[None,:,None,None],(2,12,28,28)).copy()
    clock[1] = clock[1,::-1]
    check(np.any(clock[0]!=clock[1]) and np.all(pooled(clock)==6))
    standardized = np.zeros((2,12,64),np.int16)
    standardized[:,:,0] = np.repeat(activity,3,axis=1)
    standardized[:,:,1] = -standardized[:,:,0]
    pooled_audio = standardized.reshape(2,4,3,4,16).mean((2,4))
    check(np.any(standardized[0]!=standardized[1]) and np.all(pooled_audio==0))
    return dict(unpooled_assignment=test(signal),unpooled_swapped=test(signal[::-1]),
                pooled_assignment=test(hand),pooled_swapped=test(hand[::-1]),
                temporal_collision=True,acoustic_standardized_collision=True,
                historical_clips=0,source_media=0)


def rank_proof(z):
    A = z["WEIGHT"].astype(np.int64)
    d = z["OUT"].astype(np.int64)
    Q = A.T@np.diag(d)@A
    check(np.array_equal(Q,Q.T) and np.array_equal(Q[:2,:2],np.zeros((2,2))))
    check(np.array_equal(Q[2:,2:],np.zeros((2,2))))
    check(np.array_equal(Q[:2,2:],[[2,-2],[-2,2]]))
    minor = int(Q[0,0]*Q[2,2]-Q[2,0]**2)
    check(minor==-4)
    return dict(nonzero_minor=minor,rank_upper_bound=len(d),rank_lower_bound=2,
                direct_integer_parameters=int(d.size+A.size))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hia-deps",type=pathlib.Path,required=True)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    f = ROOT/"history_av_event.py"
    check(sha(f.read_bytes())=="af287bd08ef5dafafd57afadb9b6cb7f40af1e0485fb7c26edafdca32c3fbbf6")
    z = runpy.run_path(str(f))
    h = z["Hia"](args.hia_deps)
    report = dict(lattices=[pair_lattice(h,z["rank"],t) for t in (4,24)],rank=rank_proof(z),
                  counterexample=witness(z,h),hia=h.receipt())
    data = json.dumps(report,sort_keys=True,separators=(",",":")).encode()+b"\n"
    out = pathlib.Path(__file__).with_suffix(".json")
    if args.check:
        check(out.read_bytes()==data)
    else:
        with out.open("xb") as f:
            f.write(data)
    print(data.decode())


if __name__=="__main__":
    main()
