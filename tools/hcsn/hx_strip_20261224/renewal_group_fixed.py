"""Generate a C1 adjacent-count draw with exact Q30 probabilities and a single 61-bit word."""

from pathlib import Path
import sys
from renewal_fixed import Code, Q, MAXPOP, REJECT

DEN = 2 * Q * Q


def build():
    s = Code()
    s.src = ["hia-asm.v1 hepta.hia.program.v6 hcsn_counts", "exports(renewal_count)"]
    s.begin("renewal_count", "m", "p", "word")
    s.guard([("m", MAXPOP), ("p", Q), ("word", DEN - 1)], "decode(m,p,word)")
    s.block("decode", "size", "prob", "u")
    x = s.mul("size", "prob", "expected")
    j = s.rounded(x, Q, "center")
    ok = s.le(j, 0)
    s.emit(f"branch {ok} lower(expected,u) check(size,expected,center,u)")
    s.block("lower", "left", "unit")
    upper = s.mul("left", 2 * Q)
    cut = s.sub(DEN, upper)
    t = s.le(cut, "unit")
    s.emit(f"branch {t} one() zero()")
    s.block("zero")
    s.emit(f"ret({s.arg(0)})")
    s.block("one")
    s.emit(f"ret({s.arg(1)})")
    s.block("check", "capacity", "target", "index", "w")
    base = s.mul("index", Q, "base")
    ok = s.le("capacity", "index")
    s.emit(f"branch {ok} upper(base,target,index,w) middle(base,target,index,w)")
    s.block("upper", "full", "right", "last", "dice")
    threshold = s.mul(s.sub("full", "right"), 2 * Q)
    keep = s.le(threshold, "dice")
    s.emit(f"branch {keep} same(last) less(last)")
    s.block("middle", "grid", "amount", "pivot", "draw")
    frac = s.sub(s.add("amount", Q // 2), "grid", "residue")
    rest = s.sub(Q, frac)
    lo = s.mul(rest, rest)
    hi = s.sub(DEN, s.mul(frac, frac), "cut")
    ok = s.le(lo, "draw")
    s.emit(f"branch {ok} choose(pivot,draw,cut) less(pivot)")
    s.block("choose", "k", "uniform", "edge")
    more = s.le("edge", "uniform")
    s.emit(f"branch {more} add(k) same(k)")
    s.block("less", "hi")
    s.emit(f"ret({s.sub('hi',1)})")
    s.block("same", "mid")
    s.emit("ret(mid)")
    s.block("add", "lo")
    s.emit(f"ret({s.add('lo',1)})")
    s.end()
    return "\n".join(s.src) + "\n"


def reference(m, p, u):
    if not (0 <= m <= MAXPOP and 0 <= p <= Q and 0 <= u < DEN):
        return REJECT
    x = m * p
    k = (x + Q // 2) // Q
    if k == 0:
        return int(u >= DEN - 2 * Q * x)
    if k == m:
        return m - int(u < 2 * Q * (m * Q - x))
    delta = x - k * Q
    return k - int(u < (Q // 2 - delta) ** 2) + int(u >= DEN - (Q // 2 + delta) ** 2)


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(build())
