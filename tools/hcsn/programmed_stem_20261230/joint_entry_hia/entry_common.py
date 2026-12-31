"""Frozen physical matrices, exact value functions, and the HIA external input ABI."""
import base64
import ctypes as ct
import hashlib
import json
import math
import struct
import zlib

from entry_runtime import E,WORK,D,Bridge,check,pinned,sha,dot,exact_step

N,M,Q,K = 52,59,1<<48,10**21
T = (1,4,8,17,25,35)
MODES = ("original","moment","center","quadratic")
DRIFTS = (-290,-117,31,163,287)
OLD = WORK/"spacehold31"
MANIFEST = "0f55c7810058a866f952b1799b1ae54238f2e380024318e5b66a0a4e66cba340"
FIELDS = "b6429bd31e68f800704e1348fe74bc5440706477ca1d5cc34b97276ee66434cd"
PROTOCOL = "ec1ce2f3fcdf3db61deabb8fd70f87f3b80d4616"
CAP = K//100
VEC = struct.Struct("<59Q")
ROW = struct.Struct("<60Q")
STATE = struct.Struct("<62Q")


def inputs():
    pinned(OLD/"RESULTS.json",MANIFEST)
    pinned(OLD/"Q48.json",FIELDS)
    received = json.loads((OLD/"RESULTS.json").read_bytes())
    for name,fingerprint in received["pins"].items():
        pinned(E/name,fingerprint)
    raw = zlib.decompress(base64.b64decode((OLD/"POINTS.z.b64").read_bytes().strip(),validate=True))
    check(sha(raw)==received["points_sha"])
    points = json.loads(raw)
    fields = json.loads((OLD/"Q48.json").read_bytes())
    check(len(fields)==20 and set(points)==set(MODES))
    nodes = {}
    for name,(rs,off) in points.items():
        check(len(rs)==1740 and len(off)==360)
        stats = received["nodes"]["stats"][name]
        check(stats["n"]==len(rs) and sum(v[2] for v in rs)==stats["sum_abs"])
        check(stats["max_defect"]==max(v[3] for v in rs) and stats["max_abs"]==max(v[2] for v in rs))
        check(sum(v[3]<=CAP for v in rs)==stats["passed"])
        for t,j,a,b,u in rs:
            check(t in T and 0<=j<M-1 and 0<=a<=b and u in DRIFTS)
            key = name,DRIFTS.index(u),j,t
            check(key not in nodes)
            nodes[key] = a,b
    return fields,nodes,points


def matrix(fields,name,i):
    key = f"{name}_{i}"
    b = (OLD/(key+".q48")).read_bytes()
    check(len(b)==28320 and sha(b)==fields[key]["sha"])
    check(zlib.decompress(base64.b64decode(fields[key]["data"],validate=True))==b)
    *p,r = VEC.iter_unpack(b)
    check(len(p)==M)
    for j,row in enumerate(p):
        check(sum(row)==Q)
        if j<N:
            check(row[N]+row[N+1]==r[j] and sum(row[N+2:-1])==0)
            if name=="original":
                check(row[N+1]==0)
        else:
            dest = j+1 if j<57 else 12 if j==57 else 58
            check(row[dest]==Q and r[j]==0)
    return b,p,r


def backward(p,r):
    """Integer numerator V_k at denominator Q^k. Independent of rounded forward path."""
    values = [[0]*M]
    for k in range(max(T)):
        previous = values[-1]
        values.append([(u<<(48*k))+dot(row,previous) for row,u in zip(p,r)])
    return values


def enter(fn,b,source):
    check(type(source) is bytes and len(source)==ROW.size)
    out = ct.create_string_buffer(STATE.size)
    check(fn(b,len(b),source,len(source),out,STATE.size)==0,"native enter")
    x = ROW.unpack(source)
    observed = STATE.unpack(out.raw)
    check(observed==(*x[:M],1,x[M],0),"first row changed")
    return observed


def scale(num,den):
    return (num*K+den-1)//den


def carry_bound(a,b,actual,upper):
    check(0<=a<=b and 0<=actual<=upper)
    return [max(0,a-actual),a+actual,b+upper]


def path(bridge,p,r,back,node=None,initial=None):
    """Start at a pure node or a once-only dynamic first step."""
    check((node is None)!=(initial is None))
    direct = initial is not None
    if direct:
        check(initial[M]==1 and initial[-1]==0)
        x = tuple(initial[:M])
        hi,lo = initial[-2:]
    else:
        x = tuple(Q*int(k==node) for k in range(M))
        hi = lo = 0
    oracle = list(x)
    cumulative = hi*Q+lo
    reward_span = max(r)-min(r)
    checks = 0
    result = []
    digest = hashlib.sha256()
    mass_budget = reward_budget = 0
    if direct:
        digest.update(STATE.pack(*initial))
    for k in range(1,max(T)+1):
        if not direct or k>1:
            y = bridge.activate(x,hi,lo)
            comparison,moved,_,_ = exact_step(oracle,p,r,cumulative)
            check(y==comparison,("integer mismatch",node,k))
            checks += len(y)
            oracle = comparison[:M]
            cumulative = comparison[-2]*Q+comparison[-1]
            x = y[:M]
            hi,lo = y[-2:]
            check(sum(x)==Q)
            digest.update(bridge.dst.raw)
            reward_budget += mass_budget*reward_span
            mass_budget += moved
        if direct:
            stored = (initial[-2]<<(48*(k-1)))+dot(initial[:M],back[k-1])
        else:
            stored = back[k][node]
        # Actual cumulative reward error relative to denominator Q^k.
        error = abs((cumulative<<(48*k))-(stored<<96))
        denom = 1<<(48*k+96)
        check(error*(Q**3)<=reward_budget*denom,("rounding bound",node,k))
        check(8*reward_budget<=M*k*(k-1)*Q*Q,"uniform bound")
        if k in T:
            result.append((k,cumulative,scale(error,denom),scale(reward_budget,Q**3)))
    return result,digest.hexdigest(),checks


def save_records(filename,records):
    raw = json.dumps(records,sort_keys=True,separators=(",",":")).encode()
    data = base64.b64encode(zlib.compress(raw,9))+b"\n"
    target = D/filename
    if target.exists():
        check(zlib.decompress(base64.b64decode(target.read_bytes()))==raw,filename)
    else:
        with target.open("xb") as fp:
            fp.write(data)
    return sha(raw)
