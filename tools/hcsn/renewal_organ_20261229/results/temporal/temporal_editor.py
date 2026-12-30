"""Python interface to hand-written HIA v9. All buffers are fresh, local, disjoint."""
from pathlib import Path
import ctypes as C
from hashlib import sha256
import sys
N=4096
Z=32768
A=1<<20
SHIFT=A+13*Z
WORDS=32+2*N
U=C.c_uint64
ELF='34f920cecb36fc2f8108097ae2ceb54f6a366595bbc1bc8009910ee6f5165a98'
def check(c):
    if not c:raise ValueError('address editor input or result')
def bounded(v,lo,hi):
    check(type(v) is int and lo<=v<=hi)
    return v
def weight(v):return Z+bounded(v,1-Z,Z-1)
def form(old,alternative,prices,targets,protected,*,bias=0,bipolar=False):
    """targets={x:(+1/-1,margin)}, protected={x:margin}. Exactly one mode per address."""
    check(len(old)==len(alternative)==len(prices)==12 and type(bipolar)is bool)
    header=[weight(bias)]
    for a,b,c in zip(old,alternative,prices,strict=True):
        header.extend((weight(a),weight(b),bounded(c,1,65535)))
    header.append(int(bipolar))
    rules=[0]*N
    for x,m in protected.items():
        rules[bounded(x,0,N-1)]=A+bounded(m,1,A-1)
    for x,(label,m) in targets.items():
        check(bounded(label,-1,1)!=0 and not rules[bounded(x,0,N-1)])
        rules[x]=(2 if label==1 else 3)*A+bounded(m,1,A-1)
    check(any(rules))
    return (U*(N+38))(*header,*rules)
def maskbytes(masks):
    b=bytearray(N//8)
    for i in masks:b[i>>3]|=1<<(i&7)
    return bytes(b)
class Editor:
    def __init__(self,elf):
        if sys.byteorder!='little' or C.sizeof(C.c_void_p)!=8:raise ValueError('little endian 64 bit')
        p=Path(elf).resolve()
        check(sha256(p.read_bytes()).hexdigest()==ELF)
        self.lib=C.CDLL(str(p))
        for f in (self.lib.temporal,self.lib.edit12):
            f.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
            f.restype=U
    def temporal(self,w,tokens,*,bias=0,bipolar=False):
        """All overlapping two-tick scores, address = previous + 64*current."""
        check(len(w)==12 and type(bipolar)is bool and 2<=len(tokens)<=131058)
        data=[weight(bias),*map(weight,w),int(bipolar),*[bounded(t,0,63) for t in tokens]]
        src=(U*len(data))(*data)
        dst=(U*(len(tokens)-1))()
        check(self.lib.temporal(src,C.sizeof(src),dst,C.sizeof(dst))==0)
        return [(u&4095,(u>>12)-13*Z)for u in dst]
    def propose(self,old,alternative,prices,targets,protected,*,bias=0,bipolar=False):
        """No mutation. 'weights' is the native proposed head or original on refusal.
        Return exact certificate per mask, including the smallest worst address.
        """
        src=form(old,alternative,prices,targets,protected,bias=bias,bipolar=bipolar)
        dst=(U*WORDS)()
        status=self.lib.edit12(src,C.sizeof(src),dst,C.sizeof(dst))
        check(status in (0,2))
        feasible=tuple(m for m in range(N)if dst[32+2*m]>=SHIFT<<12)
        cost=tuple(dst[33::2])
        slack=tuple((v>>12)-SHIFT for v in dst[32::2])
        address=tuple(v&4095 for v in dst[32::2])
        price=min((cost[i] for i in feasible),default=A)
        optimal=tuple(m for m in feasible if cost[m]==price)
        mask=optimal[0]if optimal else N
        check(tuple(dst[:8])==(len(feasible),len(optimal),price,mask,bias+Z,int(bipolar),
                                dst[32],len(targets)+len(protected)))
        check((status==0)==bool(feasible))
        edited=tuple(v-Z for v in dst[8:20])
        before=tuple(v-Z for v in dst[20:32])
        check(before==tuple(old) and edited==tuple((alternative if mask>>i&1 else old)[i]for i in range(12)))
        return dict(accepted=not status,mask=mask if feasible else None,
                    minimum_cost=price if feasible else None,optimal=optimal,feasible=feasible,
                    weights=edited,restore=before,cost=cost,slack=slack,address=address,
                    feasible_sha256=sha256(maskbytes(feasible)).hexdigest(),
                    request_sha256=sha256(bytes(src)).hexdigest(),
                    receipt_sha256=sha256(bytes(dst)).hexdigest())
