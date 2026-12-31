"""Exact bounded order coding in 16 bytes per source pair. Synthetic verification only."""
import argparse, hashlib, itertools, json, math, os, pathlib, random, runpy, struct
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
ROOT = pathlib.Path(__file__).resolve().parent
T = 18
ASM = """hia-asm.v1 hepta.hia.program.v9 hcsn_order_codec
fn join(offset:i64,digit:i64,radix:i64,tail:i64) -> (i64) effects(trap) entry(start)
block start(offset:i64,digit:i64,radix:i64,tail:i64)
  prod:i64 = int.mul.checked(digit,radix)
  base:i64 = int.add.checked(offset,prod)
  total:i64 = int.add.checked(base,tail)
  ret(total)
end
fn digit(code:i64,offset:i64,radix:i64) -> (i64) effects(trap) entry(start)
block start(code:i64,offset:i64,radix:i64)
  delta:i64 = int.sub.checked(code,offset)
  quotient:i64 = int.div.checked(delta,radix)
  ret(quotient)
end
fn tail(code:i64,offset:i64,index:i64,radix:i64) -> (i64) effects(trap) entry(start)
block start(code:i64,offset:i64,index:i64,radix:i64)
  delta:i64 = int.sub.checked(code,offset)
  prod:i64 = int.mul.checked(index,radix)
  rest:i64 = int.sub.checked(delta,prod)
  ret(rest)
end
fn centered(removed:i64,size:i64,total:i64) -> (i64) effects(trap) entry(start)
block start(removed:i64,size:i64,total:i64)
  pair:i64 = int.add.checked(removed,removed)
  joined:i64 = int.add.checked(pair,size)
  value:i64 = int.sub.checked(joined,total)
  ret(value)
end
"""


def check(x):
    if not x:
        raise ValueError("order domain")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def count(t):
    N = [1]
    offsets = [[]]
    for n in range(1,t+1):
        c = 0
        row = []
        for k in range(1,n+1):
            row.append(c)
            c += math.comb(n,k)*N[n-k]
        N.append(c)
        offsets.append(row)
        # Independent formula: ordered partitions by number of occupied levels.
        other = sum(sum((-1)**j*math.comb(k,j)*(k-j)**n for j in range(k+1)) for k in range(1,n+1))
        check(c==other)
    return N,offsets


N,OFF = count(24)


def subset_rank(indexes):
    # Increasing zero-based positions, colex order.
    return sum(math.comb(v,j) for j,v in enumerate(indexes,1))


def subset(n,k,u):
    check(0<=u<math.comb(n,k))
    i = n-1
    a = []
    for j in range(k,0,-1):
        while math.comb(i,j)>u:
            i -= 1
        a.append(i)
        u -= math.comb(i,j)
        i -= 1
    check(u==0)
    return tuple(reversed(a))


class Engine:
    def __init__(self,path):
        p = ROOT/"history_rls_q23_hia.py"
        check(sha(p.read_bytes())=="778814c3a50fce59f624359788429553a2c3a61235b6c6a3cae66172c4a34f26")
        self.compiler = runpy.run_path(str(p))["deps"](path)
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine, execute_program
        self.engine = _Machine
        self.program = assemble_program(ASM)
        self.vm = None
        self.calls = self.steps = self.public = 0
        for n in (1,2,6,12,T):
            for k in {1,n}:
                base = OFF[n][k-1]
                radix = N[n-k]
                value = math.comb(n,k)-1
                total = base+value*radix+radix-1
                tests = [("join",(base,value,radix,radix-1)),("digit",(total,base,radix)),
                         ("tail",(total,base,value,radix)),("centered",(n-k,k,n))]
                for f,args in tests:
                    check(self.call(f,*args)==execute_program(self.program,f,list(args))["result"])
                    self.public += 1

    def call(self,name,*args):
        if self.vm is None or self.vm.steps>999000:
            if self.vm is not None:
                self.steps += self.vm.steps
            self.vm = self.engine(self.program,1_000_000,4096,None,256)
        self.calls += 1
        return self.vm.invoke(self.vm.functions[name],tuple(map(int,args)))[0]


def ordinal(x):
    return [sum((v>t)-(v<t) for t in x) for v in x]


def encode(x,h=None):
    x = list(x)
    check(0<len(x)<=T and all(isinstance(v,(int,float)) and math.isfinite(v) for v in x))
    parts = []
    while x:
        n = len(x)
        low = min(x)
        positions = [j for j,v in enumerate(x) if v==low]
        k = len(positions)
        digit = subset_rank(positions)
        check(0<=digit<math.comb(n,k))
        parts.append((n,OFF[n][k-1],digit,N[n-k]))
        x = [v for v in x if v!=low]
    code = 0
    for n,base,digit,radix in reversed(parts):
        check(0<=code<radix)
        value = base+digit*radix+code
        if h:
            check(h.call("join",base,digit,radix,code)==value)
        check(value<N[n]<2**62)
        code = value
    return code


def decode(code,t=T,h=None):
    check(isinstance(code,int) and 0<t<=T and 0<=code<N[t])
    remaining = list(range(t))
    result = [None]*t
    while remaining:
        n = len(remaining)
        k = max(k for k in range(1,n+1) if OFF[n][k-1]<=code)
        base = OFF[n][k-1]
        radix = N[n-k]
        index,tail = divmod(code-base,radix)
        rank = 2*(t-n)+k-t
        if h:
            check(h.call("digit",code,base,radix)==index)
            check(h.call("tail",code,base,index,radix)==tail)
            check(h.call("centered",t-n,k,t)==rank)
        take = set(subset(n,k,index))
        for j in take:
            result[remaining[j]] = rank
        remaining = [v for j,v in enumerate(remaining) if j not in take]
        code = tail
    check(code==0 and all(x is not None for x in result))
    return result


def pack(v,a,h=None):
    check(len(v)==len(a)==T)
    return struct.pack("<QQ",encode(v,h),encode(a,h))


def unpack(b,h=None):
    check(len(b)==16)
    return [decode(c,T,h) for c in struct.unpack("<QQ",b)]


def verify(h):
    check(N[T]**2<2**128<N[T+1]**2)
    check(math.factorial(20)**2<2**128<math.factorial(21)**2)
    subsets = 0
    for n in range(1,T+1):
        for k in range(1,n+1):
            for q in itertools.combinations(range(n),k):
                check(subset(n,k,subset_rank(q))==q)
                subsets += 1
    complete = 0
    for t in range(1,7):
        for i in range(N[t]):
            vm = h if t<=5 else None
            z = decode(i,t,vm)
            check(encode(z,vm)==i and ordinal(z)==z)
            complete += 1
    boundary = 0
    for n in range(1,T+1):
        for k in range(1,n+1):
            first = OFF[n][k-1]
            last = first+math.comb(n,k)*N[n-k]-1
            for code in (first,last):
                z = decode(code,n,h)
                check(encode(z,h)==code and ordinal(z)==z)
                boundary += 1
    rng = random.Random(798851)
    tested = 0
    for bound in (1,2,3,4,16,128,2**23):
        for _ in range(32):
            v,a = [[rng.randrange(bound) for _ in range(T)] for _ in range(2)]
            b = pack(v,a,h)
            check(len(b)==16 and unpack(b,h)==[ordinal(v),ordinal(a)])
            tested += 1
    rejected = 0
    for b in (b"",bytes(15),bytes(17),struct.pack("<QQ",N[T],0),
              struct.pack("<QQ",0,N[T]),bytes([255])*16):
        try:
            unpack(b,h)
        except ValueError:
            rejected += 1
    check(rejected==6)
    return dict(subsets=subsets,exhaustive_small_orders=complete,radix_endpoints=boundary,
                synthetic_pairs=tested,invalid_packets_rejected=rejected,
                bits_for_two={n:(N[n]**2-1).bit_length() for n in (4,18,19,24)},
                exact_order_counts={n:str(N[n]) for n in (4,18,19,24)},
                bits_each=(N[T]-1).bit_length(),bytes_each_pair=16,
                seed=798851,real_samples=0,
                hia=dict(compiler=h.compiler,steps=h.steps+h.vm.steps,calls=h.calls,
                         program_sha256=sha(ASM.encode()),public=h.public))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hia-deps",type=pathlib.Path,required=True)
    p.add_argument("--check",action="store_true")
    args = p.parse_args()
    h = Engine(args.hia_deps)
    stat = verify(h)
    entries = N[:T+1]+[v for row in OFF[:T+1] for v in row]
    table = b"".join(struct.pack("<Q",x) for x in entries)
    stat.update(table_bytes=len(table),table_sha256=sha(table))
    result = json.dumps(stat,sort_keys=True,separators=(",",":")).encode()+b"\n"
    for suffix,data in ((".hepta",ASM.encode()),(".u64",table),(".json",result)):
        out = pathlib.Path(__file__).with_suffix(suffix)
        if args.check:
            check(out.read_bytes()==data)
        else:
            with out.open("xb") as f:
                f.write(data)
    print(result.decode())


if __name__=="__main__":
    main()
