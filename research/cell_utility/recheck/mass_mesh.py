"""One portable peer. Python 3.9+, integer arithmetic, no filesystem I/O."""
from base64 import b64encode,b64decode
from hashlib import sha256
from math import isqrt
from time import process_time_ns,perf_counter_ns
from struct import pack,unpack,iter_unpack
import json
import sys
import zlib

Q = 1<<24
PINS = ["8ab6166e413c2f7317d40ff10ca4a7e7239f1471a1762f4569b2aec550a4f63d","584ed507951075e9f29695aadaa4ee31a986d8897d985808ce0dbb41aa7d4259","f0e94da94c2723fceb190e46a0957ef2bec215a2c52a601b166c052cdb8da0b3","4b8c47c8539c623698b20724a16040a7ffb8ae8a4875031a7b91bfb1ff44f436"]
SIZES = [37,25,25,27]
PANEL = "8f32986069e304551a626b6da48922791e911bd923d017672e3fc9ef56048dff"
CONTRACT = sha256(("M:63i8,+31,l2,Q24,ridge1/4,bias0,count^-.5,60:4x15,v1:"+PANEL+"".join(PINS)).encode()).digest()


def need(ok,label):
    if not ok:
        raise ValueError(label)


def tag(b):
    return sha256(b).hexdigest()


def enc(b):
    return b64encode(b).decode()


def dec(s):
    return b64decode(s,validate=True)


def nearest(a,b):
    """Round a/sqrt(b) with exact halves going to the even integer."""
    z = a*a
    t = isqrt(z//b)
    gap = 4*z-(2*t+1)**2*b
    t += gap>0 or (gap==0 and t%2==1)
    return -t if a<0 else t


def normalize(features):
    v = (*features,31)
    norm = sum(k*k for k in v)
    return [nearest(Q*k,norm) for k in v]


def contribution(j,raw):
    need(0<=j<4 and tag(raw)==PINS[j] and len(raw)==SIZES[j]*66,"source")
    ids = []
    stats = {}
    gram = [0]*2080
    for i,k,*f in iter_unpack("<HB63b",raw):
        need(i<712 and k<60 and (not ids or ids[-1]<i),"unique id")
        ids.append(i)
        x = normalize(f)
        acc = stats.setdefault(k,[0]*65)
        acc[64] += 1
        z = 0
        for p,u in enumerate(x):
            acc[p] += u
            for r in range(p,64):
                gram[z] += u*x[r]
                z += 1
    payload = (CONTRACT+bytes.fromhex(PINS[j])+bytes([j,len(ids),len(stats)])+
               pack("<%dH"%len(ids),*ids)+pack("<2080q",*gram)+
               b"".join(pack("<BB64i",k,v[-1],*v[:-1]) for k,v in sorted(stats.items())))
    return payload+sha256(payload).digest()


def merge(messages,mask):
    need(mask in (15,11) and len(messages)==bin(mask).count("1"),"round")
    gram = [0]*2080
    rhs = [[0]*64 for _ in range(60)]
    counts = [0]*60
    seen = set()
    for index,raw in zip([j for j in range(4) if (mask>>j)&1],messages):
        need(raw[:32]==CONTRACT and raw[32:64]==bytes.fromhex(PINS[index]),"pins")
        body = raw[:-32]
        need(sha256(body).digest()==raw[-32:],"receipt")
        j,n,r = body[64:67]
        need(j==index and n==SIZES[j] and 0<r<=n and len(body)==67+2*n+16640+258*r,"shape")
        offset = 67+2*n
        ids = unpack("<%dH"%n,body[67:offset])
        need(max(ids)<712 and ids==tuple(sorted(set(ids))) and seen.isdisjoint(ids),"sample")
        seen.update(ids)
        for p,v in enumerate(unpack("<2080q",body[offset:offset+16640])):
            need(abs(v)<=n*Q*Q,"Gram range")
            gram[p] += v
        last,total = -1,0
        for k,c,*x in iter_unpack("<BB64i",body[offset+16640:]):
            need(last<k<60 and c>0 and max(map(abs,x))<=c*Q,"RHS")
            total += c
            last = k
            counts[k] += c
            for i,v in enumerate(x):
                rhs[k][i] += v
        need(total==n,"count")
    return gram,rhs,counts



def exact_div(x,y):
    a,b = divmod(x,y)
    need(b==0,"nonintegral")
    return a


def fit(gram,rhs,counts,j):
    a = [[0]*64+[v[i] for v in rhs[15*j:15*j+15]] for i in range(64)]
    p = 0
    for i in range(64):
        for k in range(i,64):
            a[i][k] = a[k][i] = gram[p]
            p += 1
        a[i][i] += Q*Q//4
    original = [r[:] for r in a]
    previous = 1
    for i in range(63):
        pivot = a[i][i]
        need(pivot>0,"not SPD")
        for k in range(i+1,64):
            row = a[k]
            for h in range(i+1,79):
                row[h] = exact_div(row[h]*pivot-row[i]*a[i][h],previous)
        previous = pivot
    den = a[-1][63]
    need(den>0,"determinant")
    w = []
    for col in range(15):
        num = [0]*64
        for i in reversed(range(64)):
            v = den*a[i][64+col]-sum(a[i][k]*num[k] for k in range(i+1,64))
            num[i] = exact_div(v,a[i][i])
        for row in original:
            need(sum(v*u for v,u in zip(num,row))==den*row[64+col],"exact residual")
        rad = den*den*max(1,counts[15*j+col])
        result = [nearest(Q*Q*v,rad) for v in num]
        need(max(map(abs,result))<=8*Q,"weight range")
        w.append(result)
    return w


def serve(w,j,panel):
    need(tag(panel)==PANEL,"panel")
    raw = zlib.decompress(panel)
    need(len(raw)==3504*63,"rows")
    full,top = bytearray(),bytearray()
    for f in iter_unpack("<63b",raw):
        x = normalize(f)
        y = [sum(v*u for v,u in zip(x,r)) for r in w]
        s = [p//Q if p>=0 else -((-p)//Q) for p in y]
        need(max(map(abs,s))<=8*Q,"score range")
        full.extend(pack("<15q",*s))
        v = max(s)
        top.extend(pack("<Bi",15*j+s.index(v),v))
    return bytes(top),tag(full)


def measure(f):
    t,u = perf_counter_ns(),process_time_ns()
    z = f()
    return z,[perf_counter_ns()-t,process_time_ns()-u]


def main(req):
    j = req["index"]
    need(type(j) is int and 0<=j<4,"index")
    if req["stage"]=="send":
        raw = dec(req["training"])
        sent,cost = measure(lambda:contribution(j,raw))
        return dict(index=j,packet=enc(sent),bytes=len(sent),digest=tag(sent),cost=cost)
    need(req["stage"]=="train","request")
    panel = dec(req["panel"])
    mask = req["mask"]
    messages = [dec(s) for s in req["messages"]]
    key = tag(CONTRACT+bytes([mask,j])+b"".join(messages))
    w,a = measure(lambda:fit(*merge(messages,mask),j))
    (top,scores),b = measure(lambda:serve(w,j,panel))
    weights = tag(b"".join(pack("<64q",*v) for v in w))
    receipt = tag(bytes.fromhex(key+weights+scores)+top)
    return dict(index=j,mask=mask,key=key,weights=weights,scores=scores,top=enc(top),receipt=receipt,
                train=a,infer=b)


if __name__=="__main__":
    print(json.dumps(main(json.load(sys.stdin)),separators=(",",":"),sort_keys=True))
