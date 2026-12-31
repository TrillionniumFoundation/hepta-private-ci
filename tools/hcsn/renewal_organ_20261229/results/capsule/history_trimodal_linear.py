"""One scalar selector preserves every pairwise legal gap and the winning token."""
import argparse, hashlib, json, os, pathlib, runpy
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent


def check(ok):
    if not ok:
        raise ValueError("linear readout")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def generate(T,state,B,mode,raw):
    # Scores depend on the previously generated token via a public permutation.
    n = len(raw)
    result = np.zeros((n,17),np.int64)
    s = np.full(n,17*mode,np.int64)
    for i in range(17):
        active = s>=0
        if not active.any():
            break
        r = raw[active,i]
        if i:
            perm = (np.arange(90)+result[active,i-1,None])%90
            r = np.take_along_axis(r,perm,axis=1)
        if B is None:
            z = np.where(T[s[active]]!=-2,r,-2**31)
        else:
            u = state[s[active]].astype(np.int64)
            z = r-65536*(u[:,None]*B[:,0]+B[:,1])
        token = z.argmax(1)
        result[active,i] = token
        s[active] = T[s[active],token]
        check(np.all(s>=-1))
    check(np.all(s==-1))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hia-deps",required=True,type=pathlib.Path)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    path = ROOT/"history_trimodal_route.py"
    check(sha(path.read_bytes())=="fdf8f6a485d6f5449253833d106856342d9c2b78f8b20639e253dcf8b1d8e17f")
    route = runpy.run_path(str(path))
    src = route["source"]()
    T = src["grammar"]()
    q,C = route["weights"](T)
    check((ROOT/"history_trimodal_route.i8").read_bytes()==q.tobytes())
    check((ROOT/"history_trimodal_route.i16").read_bytes()==C.tobytes())
    check((ROOT/"history_trimodal_route.hepta").read_bytes()==route["ASM"].encode())
    B = C[:,1:].copy()
    padded = np.column_stack([np.zeros(90,np.int16),B])
    linear = route["penalty"](q,padded)
    # Coefficient of u^2 vanishes for tokens that never occur.
    present = (T!=-2).any(0)
    check(np.array_equal(C[:,0],present))
    diff = linear+q.astype(np.int64)[:,None]**2
    check(np.array_equal(diff==0,T!=-2) and np.all(diff[T==-2]>=1))
    check(np.max(np.abs(linear))*65536+32768<2**31)
    audit = route["hia"](src,args.hia_deps,q,padded,linear)
    gap = int(np.min(65536*diff[T==-2])-65535)
    check(gap==1)
    rng = np.random.default_rng(79311)
    stats = []
    for mode in range(3):
        raw = rng.integers(-32768,32768,size=(1024,17,90),dtype=np.int64)
        raw[0] = 0
        raw[1] = -32768
        raw[2] = 32767
        old = generate(T,q,None,mode,raw)
        new = generate(T,q,B,mode,raw)
        check(np.array_equal(old,new))
        stats.append(dict(mode=mode,rows=len(raw),tokens=int(np.count_nonzero(new)),
                          mismatches=int(np.count_nonzero(new!=old))))
    packed = B.tobytes()
    report = dict(minimum_gap=gap,historical_samples=0,features=1,
                  table_bytes=q.nbytes,coefficients=B.size,bytes=len(packed),
                  sha256=sha(packed),min_linear=int(linear.min()),max_linear=int(linear.max()),
                  hia=audit,seed=79311,synthetic=stats)
    data = json.dumps(report,sort_keys=True,separators=(",",":")).encode()+b"\n"
    for suffix,b in ((".i16",packed),(".json",data)):
        out = pathlib.Path(__file__).with_suffix(suffix)
        if args.check:
            check(out.read_bytes()==b)
        else:
            with out.open("xb") as f:
                f.write(b)
    print(data.decode())


if __name__=="__main__":
    main()
