"""Offline arithmetic checks for HRQ1. No Rust compilation or owner activation."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack
import json
import runpy

P = Path(__file__).resolve().parent
PIN = "4a6414faea24270174d31b9dcf73cbc1a39bceed6a055950db0078ad21405fc3"
CODEC = "35e2b0429a651535939630e46fb8f5ca1ca4b7530b2e929b130810a363874d5b"
M = 2**128-1


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def quotient(n, d, x):
    """Simulate the bounded algorithm and verify against unbounded Python integers."""
    radix = 1 << (n//2)
    modulus = 1 << n
    a,b = divmod(x,radix)
    p,cross = b*b,a*b
    middle = p//radix + 2*(cross%radix)
    hi = a*a + 2*(cross//radix) + middle//radix
    lo = (middle%radix)*radix + p%radix
    check(hi*modulus+lo == x*x and max(hi,lo,p,cross,middle) < modulus, "full square")
    if not d:
        return x, "repeat"
    if hi >= d:
        check(x*x//d >= modulus, "clipping")
        return modulus-1, "clipped"
    q,r = 0,hi
    for i in reversed(range(n)):
        add,gap = r + ((lo>>i)&1), d-r
        check(max(add,gap) < modulus, "bounded division")
        q *= 2
        if add >= gap:
            r = add-gap
            q += 1
        else:
            r += add
        check(r < d and q < modulus, "division invariant")
    check((q,r) == divmod(x*x,d), "exact result")
    return q,"exact"


def differential(n, points):
    result = {"cases":0,"clipped":0,"exact":0,"repeat":0}
    transcript = sha256()
    limit = 2**n-1
    for d,x in product(points, repeat=2):
        q,tag = quotient(n,d,x)
        check(q == (min(limit,x*x//d) if d else x), "prediction")
        result["cases"] += 1
        result[tag] += 1
        transcript.update(f"{d} {x} {q}\n".encode())
    result["sha256"] = transcript.hexdigest()
    return result


def residuals(points):
    count = high_count = 0
    for pred,x in product(points,repeat=2):
        e = x-pred
        z = 2*e if e>=0 else -2*e-1
        high,low = divmod(z,1<<128)
        half = (high<<127) | (low>>1)
        y = pred-half-1 if low&1 else pred+half
        check(high in (0,1) and half<=M and y == x, "signed residual")
        high_count += high
        count += 1
    return {"pairs":count,"carry_129":high_count}


def fixtures():
    ms = M.to_bytes(16,"big")
    zero = bytes(16)
    one = (1).to_bytes(16,"big")
    return [
        (5,[M,0],bytes([1,129,3])+(M-2).to_bytes(16,"big")*2),
        (0,[0,1,M],zero+one+ms),
        (1,[M]*256,ms),
        (2,[0]*128+[M]*128,b"\x7f"+zero+b"\x7f"+ms),
        (3,[0,M,0,M,0,1],b"\x02"+zero+one+ms+bytes([2,33])),
        (3,[1]*256,b"\x00"+one),
        (4,[0]*256,bytes([255,0])),
        (4,[5,6,7,8,9],bytes([4,4,5,103,137])),
        (4,[M],bytes([0,128])+ms),
        (5,[5,6,7,8,9],bytes([1,4,162,2,0])),
        (5,[1,2,3,2,1,0],bytes([5,2,10,112])),
    ]


def wires(codec):
    context = tuple(sha256(b).digest() for b in (b"head",b"normalizer",b"weights")) + (1,)
    prefix = b"hepta.cell.anchored-trace.hte5.q102.q102.q48.config.v1"+b"".join(context[:3])
    records = []
    for mode,values,payload in fixtures():
        raw = b"".join(i.to_bytes(16,"big") for i in values)
        pin = sha256(prefix+pack(">QQ",1,len(values))+raw).digest()
        blob = pack(">4sBB32s32s32sQ32s",b"HRQ1",mode,len(values)-1,*context,pin)+payload
        if codec:
            meta,rates = codec["decode"](blob,pin)
            check(meta==context and tuple(values)==rates, "expanded vector")
            rebuilt = codec["alternatives"](context,values,pin)[codec["MODES"][mode]]
            check(rebuilt == blob,"encoder bytes")
        records.append(dict(mode=mode,width=len(values),bytes=len(blob),
                            sha256=sha256(blob).hexdigest(), config=pin.hex()))
    return records


def main():
    parser = ArgumentParser()
    parser.add_argument("--codec", type=Path)
    opt = parser.parse_args()
    check(sha256((P/"rate_reader.rs").read_bytes()).hexdigest()==PIN,"reader")
    codec = None
    if opt.codec:
        check(sha256(opt.codec.read_bytes()).hexdigest()==CODEC,"codec")
        codec=runpy.run_path(str(opt.codec))
    points = sorted({k+j for b in (0,1,2,32,63,64,65,82,100,126,127,128)
                     for k in (1<<b,) for j in (-2,-1,0,1,2) if 0<=k+j<=M} |
                    {2**127+5,M-9,2**100+123})
    report = dict(scope="Python arithmetic reference, separate Rust receipt required",
                  source=PIN, full_8_bit=differential(8,range(256)),
                  selected_128_bit=differential(128,points), residuals=residuals(points),
                  fixtures=wires(codec))
    print(json.dumps(report,indent=2,sort_keys=True))


if __name__ == "__main__":
    main()
