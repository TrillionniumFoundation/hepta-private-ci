"""Research-only, reversible table codec for ordered positive Q48 shares.

Codec inputs are just the integer weights. No rates or side information are needed.
The external expected value in decode() is the SHA-256 of the ordered u48be words.
"""
from hashlib import sha256
from itertools import accumulate
from math import comb, isqrt

M = 1 << 48
MAGIC = b"HWQ1"
MODES = ("raw", "raw_end", "fixed", "fixed_end", "fixed_peak", "delta", "delta_end",
         "group_end", "group_delta_end", "rank", "mirror", "predict")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def checked(q):
    q = tuple(q)
    require(2 <= len(q) <= 256 and all(type(x) is int and x > 0 for x in q), "positive table")
    require(sum(q) == M, "mass")
    return q


def digest(q):
    return sha256(b"".join(x.to_bytes(6,"big") for x in checked(q))).digest()


def zig(x):
    return 2*abs(x) - (x < 0)


def unzig(x):
    return -(x//2+1) if x%2 else x//2


def rn(x, den=M):
    a,b = divmod(x,den)
    return a + int(2*b > den or (2*b == den and a%2 == 1))


def pack(v, bits):
    word = 0
    for x in v:
        require(0 <= x < 1 << bits, "field width")
        word = (word << bits) | x
    return word.to_bytes((len(v)*bits+7)//8, "big")


class Cursor:
    def __init__(self, src):
        self.src = src
        self.off = 0

    def get(self, n):
        b = self.src[self.off:self.off+n]
        self.off += n
        require(len(b) == n, "length")
        return int.from_bytes(b, "big")

    def values(self, n, bits):
        x = self.get((n*bits+7)//8)
        require(x.bit_length() <= n*bits, "padding")
        return [(x >> (i*bits)) & ((1 << bits)-1) for i in reversed(range(n))]

    def groups(self, n):
        out = []
        while len(out) < n:
            count, bits = self.get(1)+1, self.get(1)
            require(len(out)+count <= n, "group length")
            out.extend(self.values(count,bits))
        return out


def grouped(v):
    """Shortest contiguous groups in this grammar; shorter last block on ties."""
    cost = [0]
    prev = []
    for j in range(1,len(v)+1):
        bits = 0
        best = None
        for i in reversed(range(j)):
            bits = max(bits,v[i].bit_length())
            size = cost[i]+2+((j-i)*bits+7)//8
            if best is None or size < best[0]:
                best = size,i,bits
        cost.append(best[0])
        prev.append(best[1:])
    j = len(v)
    bodies = []
    while j:
        i,bits = prev[j-1]
        bodies.append(bytes((j-i-1,bits))+pack(v[i:j],bits))
        j = i
    return b"".join(reversed(bodies))


def rank(q):
    # Positive compositions are subsets of the gaps between consecutive units.
    return sum(comb(s-1,k) for k,s in enumerate(accumulate(q[:-1]),1))


def unrank(x, n, mass=M):
    require(0 <= x < comb(mass-1,n-1), "rank")
    cuts = [mass]
    for k in range(n-1,0,-1):
        lo,hi = k-1,cuts[-1]-1
        while hi-lo > 1:
            mid = (lo+hi)//2
            if comb(mid,k) <= x:
                lo = mid
            else:
                hi = mid
        x -= comb(lo,k)
        cuts.append(lo+1)
    cuts.append(0)
    cuts.reverse()
    return [b-a for a,b in zip(cuts,cuts[1:])]


def slope(right):
    # Estimate one decay factor from an interior triple. Transmit it explicitly.
    i = max(1,len(right)//8)
    a,b,c = right[i-1:i+2]
    t = rn(M*b,a) + rn(M*b,c)
    if t <= 2*M:
        return M-1
    return max(1, (t-isqrt(t*t-4*M*M))//2)


def filters(u):
    x = rn(u*u)
    power, coeff = M,[M]
    for _ in range(4):
        power = rn(power*x)
        coeff = [a-rn(power*b) for a,b in zip(coeff+[0],[0]+coeff)]
    return x,coeff[1:]


def project(q, mode):
    if mode in ("group_end", "group_delta_end"):
        if mode == "group_end":
            return b"",list(q[:-1])
        return b"",[zig(x-y) for x,y in zip(q[:-1],(0,)+q)]
    middle = len(q)//2
    require(len(q)%2 == 1 and middle >= 3, "odd table of at least seven entries")
    right = q[middle+1:]
    left = q[:middle][::-1]
    diff = [x-y for x,y in zip(left,right)]
    if mode == "mirror":
        return b"",list(right)+[zig(x) for x in diff]
    u = slope(right)
    x,coeff = filters(u)
    # Predict right from the previous exact value. Left uses mirror differences.
    v = []
    power = M
    for i,r in enumerate(right):
        next_power = rn(power*x)
        factor = rn(u*(M+power),M+next_power)
        guess = rn(right[i-1]*factor) if i else 0
        v.append(zig(r-guess))
        power = next_power
    for j,d in enumerate(diff):
        guess = -rn(sum(a*b for a,b in zip(coeff,reversed(diff[max(0,j-4):j]))))
        v.append(zig(d-guess))
    return u.to_bytes(6,"big"),v


def restore(mode, u, v):
    m = len(v)//2
    if mode == "mirror":
        right = v[:m]
        diff = [unzig(t) for t in v[m:]]
    else:
        x,coeff = filters(u)
        power,prev = M,0
        right,diff = [],[]
        for z in v[:m]:
            p = rn(power*x)
            ratio = rn(u*(M+power),M+p)
            prev = rn(prev*ratio)+unzig(z)
            right.append(prev)
            power = p
        for z in v[m:]:
            s = sum(diff[-k-1]*coeff[k] for k in range(min(4,len(diff))))
            diff.append(unzig(z)-rn(s))
    left = [x+y for x,y in zip(right,diff)]
    return left[::-1]+[M-sum(left)-sum(right)]+right


def encode(weights, mode="auto"):
    q = checked(weights)
    if mode == "auto":
        return min((encode(q,t) for t in supported(len(q))), key=len)
    n = len(q)
    head = MAGIC + bytes((MODES.index(mode),n-1))
    if mode in ("raw","raw_end"):
        return head + pack(q if mode=="raw" else q[:-1],48)
    if mode in ("fixed","fixed_end","fixed_peak","delta","delta_end"):
        if mode == "fixed_peak":
            i = q.index(max(q))
            head += bytes([i])
            v = q[:i]+q[i+1:]
        else:
            v = q[:-1] if mode.endswith("_end") else q
        if mode in ("delta","delta_end"):
            v = [zig(x-y) for x,y in zip(v,(0,)+v)]
        bits = max(v).bit_length()
        return head + bytes([bits])+pack(v,bits)
    if mode == "rank":
        bits = (comb(M-1,n-1)-1).bit_length()
        return head + rank(q).to_bytes((bits+7)//8,"big")
    prefix,v = project(q,mode)
    return head + prefix + grouped(v)


def supported(n):
    return MODES if n%2 and n>=7 else MODES[:-2]


def decode(blob, expected):
    require(len(blob)>=6 and blob[:4]==MAGIC, "format")
    n = blob[5]+1
    require(2 <= n <= 256 and blob[4] < len(supported(n)), "mode and width")
    mode = MODES[blob[4]]
    c = Cursor(blob[6:])
    omit = mode.endswith("_end") or mode=="fixed_peak"
    i = c.get(1) if mode=="fixed_peak" else n-1
    if mode == "rank":
        bits = (comb(M-1,n-1)-1).bit_length()
        q = unrank(c.get((bits+7)//8),n)
    elif mode in ("mirror","predict"):
        u = c.get(6) if mode=="predict" else None
        q = restore(mode,u,c.groups(n-1))
    else:
        if mode in ("group_end","group_delta_end"):
            q = c.groups(n-1)
        else:
            bits = 48 if mode in ("raw","raw_end") else c.get(1)
            q = c.values(n-int(omit),bits)
        if mode in ("delta","delta_end","group_delta_end"):
            q = list(accumulate(unzig(x) for x in q))
        if omit:
            require(i<n,"omitted index")
            q.insert(i,M-sum(q))
    require(c.off==len(c.src) and len(q)==n,"frame")
    q = checked(q)
    require(digest(q) == expected, "ordered table identity")
    return q
