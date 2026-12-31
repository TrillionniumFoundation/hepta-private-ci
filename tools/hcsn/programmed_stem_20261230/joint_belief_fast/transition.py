"""Pinned input, HIA v9 source generation, and one-shot packet expansion."""
from pathlib import Path
import hashlib
import sys

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / "joint_belief_hia"
SCRATCH = ROOT.parent.parent / "work/joint_belief_fast"
PACKET = "ce84512424e2064b29ceca90d0b39f6aa7edbc9babb0b63cde5e33938da06188"


def check(x, message="fast reader invariant"):
    if not x:
        raise ValueError(message)


def sha(b):
    return hashlib.sha256(b).hexdigest()


manifest = (OLD / "REVIEW.sha256").read_bytes()
check(sha(manifest) == "33a88c7e0e55cfa429cafe5f8d0dace7420f61451d328e6a815acacb896bf6a5")
for entry in manifest.decode().splitlines():
    digest, path = entry.split()
    check(sha((OLD / path).read_bytes()) == digest, path)
sys.path.insert(0, str(OLD))
import binding as ref
from asm import Emit
np = ref.np


def expand(packet):
    check(type(packet) is bytes and len(packet) == 256 and sha(packet) == PACKET, "wrong packet")
    lut = np.array([min(14, 9+i.bit_length()) for i in range(64)], "<u8")
    return packet + lut.tobytes()


def emit(unroll=8):
    check(unroll in (1, 2, 4, 8, 16))
    source = (OLD / "bank28.hia").read_text()
    prefix = source[:source.index("fn bank(")]
    suffix = source[source.index("block align("):]
    r = Emit()
    r.i = 10000
    r.lines = [prefix]
    n, add, sub, mul, read = r.n, r.add, r.sub, r.mul, r.load

    def high(a, b):
        return r.sel(r.lt(a, b), b, a)

    def scale(x, separate):
        # For raw x or 2*x. The index is eight times the top six bits.
        top = r.mask(r.shr(x, 54 if separate else 55), 504)
        return read("table", add(top, 256))

    for separate, name in [(True, "still"), (False, "moving")]:
        r.fn(name, "source:readbuf,stream:readbuf,state:mutbuf,model:u64,limit:u64")
        addr = add(64, mul("model", 16))
        p = read("source", addr)
        q = sub(100, p)
        h = read("source", add(addr, 8))
        one_h = sub(100, h)
        offset = mul("model", 32)
        half = n(1 << 47)
        zero = n(0)
        if separate:
            p, q = mul(p, 100), mul(q, 100)
        carry = ["source", "stream", "state", offset, "limit", p, q, h, one_h]
        r.line("  jump step(" + ",".join(carry + [n(48), half, half, zero, zero]) + ")")
        args = ["table", "seq", "dest", "pos", "endat", "yes", "no", "cross", "stay"]
        names = args + ["cursor", "u", "v", "i", "j"]
        types = ["readbuf", "readbuf", "mutbuf"] + ["u64"]*11
        r.line("block step(" + ",".join(a+":"+b for a, b in zip(names, types)) + ")")
        u, v, i, j = "u", "v", "i", "j"
        for t in range(unroll):
            a = read("seq", "cursor" if not t else add("cursor", 8*t))
            positive = r.eq(a, 1)
            px = r.sel(positive, "yes", "no")
            py = r.sel(positive, "no", "yes")
            if separate:
                x, y = mul(u, px), mul(v, py)
                sx, sy = scale(x, True), scale(y, True)
            else:
                x = mul(px, add(mul("stay", u), mul("cross", v)))
                y = mul(py, add(mul("cross", u), mul("stay", v)))
                sx = sy = scale(add(x, y), False)
            u, v = r.shr(x, sx), r.shr(y, sy)
            i = add(i, sx)
            j = add(j, sy) if separate else i
        nxt = add("cursor", 8*unroll)
        again = args + [nxt, u, v, i, j]
        done = ["dest", "pos", u, v, i, j]
        r.line("  branch "+r.lt(nxt, "endat")+" step("+",".join(again)+") done("+",".join(done)+")")
        r.line("block done(out:mutbuf,at:u64,left:u64,right:u64,el:u64,er:u64)")
        for j, value in enumerate(("left", "right", "el", "er")):
            r.write("out", add("at", 8*j), value)
        r.ret(high("el", "er"))
        r.end()

    def size(key):
        val = r.put("buffer.len("+key+")", "usize")
        return r.put('int.cast('+val+') {"mode":"checked"}')

    r.fn("bank", "w:readbuf,u:readbuf,d:mutbuf", "u32")
    b = size("u")
    ok = r.AND(r.eq(size("w"), 768), r.eq(size("d"), 416))
    ok = r.AND(ok, r.OR(r.eq(b, 560), r.OR(r.eq(b, 816), r.eq(b, 1072))))
    r.line("  branch "+ok+" run(w,u,d,"+b+") reject()")
    r.line("block run(a:readbuf,obs:readbuf,out:mutbuf,bound:u64)")
    peak = n(0)
    for j in range(12):
        cell = r.call("moving" if j % 4 else "still", "a", "obs", "out", j, "bound")
        peak = high(peak, cell)
    zero = n(0)
    r.line("  jump align(a,obs,out,"+peak+","+zero+","+zero+")")
    r.lines.append(suffix)
    return "\n".join(r.lines)
