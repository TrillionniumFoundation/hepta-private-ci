"""Adversarial and independently seeded tests. Does not read formal samples."""
from pathlib import Path
import hashlib
import random
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from settings import np, save, check
from series_native import build
from series_bridge import batch
from series_oracle import S, START, P, C, oracle


def trials():
    e = [S]+[0]*15
    yield e,e
    yield START,[S]*16
    yield START,[S]*3+[0]*13
    yield START,[S]*5+[0]*11
    yield START,[1,1]+[0]*14
    yield [1,S-1]+[0]*14,[1]+[0]*15
    yield [S-1,1]+[0]*14,[S-1,1]+[0]*14
    yield [C]*15+[C+P],[S,S]+[0]*14
    yield [C+1,C]+[C]*13+[C+P-1],[S,S]+[0]*14
    for k in range(16):
        # Sum=16P, every quota shares the same fractional remainder k/16.
        yield START,[P+k]*15+[P-15*k]
    for i in range(16):
        x = [0]*16
        x[i] = S
        yield x,[S]*16
        yield START,x
    for a in range(1,17):
        for b in range(1,17):
            yield [1]*15+[S-15],[a,b]+[0]*14
    rng = random.Random(2026123101)
    for i in range(8192):
        cuts = sorted([0,S]+[rng.randint(0,S) for _ in range(15)])
        w = [b-a for a,b in zip(cuts,cuts[1:])]
        l = [rng.randint(0,S) if i%2==0 else rng.choice([0,1,2,S-1,S]) for _ in range(16)]
        l[w.index(max(w))] = S
        yield w,l


def invalid(fn):
    w,l = START,[S]*16
    extreme = (2**64-1,)
    bad = [([S,1]+[0]*14,l),(w,[0]*16),(w,[S+1]*16),([S+1]+[0]*15,l),
           ([S]+[0]*15,[0,S]+[0]*14),(w,extreme*16),(extreme*16,l),
           ([0]*16,l),([1]*16,l),([S]*16,[S]*16)]
    for x,y in bad:
        try:
            oracle(x,y)
        except ValueError:
            pass
        else:
            raise AssertionError("oracle accepted")
    lengths = [(127,128,656),(128,127,656),(128,128,655),
               (136,128,656),(128,136,656),(128,128,664)]
    for x,y,sizes in [(*pair,(128,128,656)) for pair in bad]+[(w,l,t) for t in lengths]:
        a,b = np.array([*x,0],"<u8"),np.array([*y,0],"<u8")
        d = np.full(83,123456,"<u8")
        check(fn(a.ctypes.data,sizes[0],b.ctypes.data,sizes[1],d.ctypes.data,sizes[2])==1)
        check(np.all(d==123456),"mutated on reject")
    return len(bad)+len(lengths)


def exercise(fn,receipt):
    w,l = (np.asarray(x,"<u8") for x in zip(*trials()))
    out = batch(fn,w,l)
    check(np.all(out[:,:16].sum(axis=1)==S))
    check(np.all(out[:,:16]>=C))
    check(list(out[2,:3])==[C+P//3+1,C+P//3+1,C+P//3])
    for k,row in enumerate(out[9:25]):
        check(row[81]==k and list(row[64:80])==list(range(16)))
        check((row[:16]-row[16:32]-C).tolist()==[int(i<k) for i in range(16)])
    amplified = int(np.abs(out[7,:16].astype("i8")-out[8,:16].astype("i8")).sum()//2)
    check(amplified>1)
    return dict(build=receipt,valid=len(w),invalid=invalid(fn),words_checked=out.size,
                max_numerator_bits=(int(out[:,48:64].max())*P).bit_length(),
                one_unit_amplification=amplified,min_total=int(out[:,80].min()),max_total=int(out[:,80].max()),
                histogram_left=np.bincount(out[:,81].astype("i8"),minlength=16).tolist(),
                traces=hashlib.sha256(out.tobytes()).hexdigest())


if __name__=="__main__":
    with build() as (fn,receipt):
        result = exercise(fn,receipt)
        save("CHECKS.json",result)
        print(result)
