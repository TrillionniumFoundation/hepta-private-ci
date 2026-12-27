"""Finite-table check at the two fixed encoding grids. No input or row contents in output."""
from hashlib import sha256
import itertools
import json
from pathlib import Path
from statistics import median
import struct
import sys
from time import perf_counter_ns as now
import numpy as np
from owner_increment import data
from owner_integer import State,S,adj,combine,bits,dot,need
from owner_witness import evidence,reject


def load(folder):
    pins = {"minimum_readout":"dc8be6eaa867de22fe6e152185aab4e0469eeec37f3ff5396c79bd7dc5008e2f",
            "checked_rows":"eb4c540aecf20a81ea89e2a41e2ed0cd9bd633e1e81ce24d0a898d85cd416033"}
    from types import ModuleType
    mods = []
    for name,key in pins.items():
        source = (folder/(name+".py")).read_bytes()
        need(sha256(source).hexdigest()==key and name not in sys.modules)
        mod = ModuleType(name)
        exec(compile(source,name+".py","exec"),mod.__dict__)
        sys.modules[name] = mod
        mods.append(mod)
    return pins,mods[0].verify,mods[1].CheckedRows


def prepare(a):
    d,q = adj([[dot(r,x) for x in a] for r in a])
    z = tuple(combine(t,a) for t in q)
    return d,q,z


def build(z,d):
    # Gray order improves locality. Store by ordinary bitmask.
    acc = [-4*sum(row) for row in zip(*z,strict=True)]
    table = [None]*256
    prev = 0
    for t in range(256):
        code = t^(t>>1)
        if t:
            change = code^prev
            i = change.bit_length()-1
            step = 8 if code&change else -8
            acc = [v+step*u for v,u in zip(acc,z[i],strict=True)]
        table[code] = struct.pack("<384I",*(bits(S*v,d) for v in acc))
        prev = code
    return tuple(table)


def send(table,y):
    return b"".join(table[sum(1<<i for i,v in enumerate(row) if v==4)]
                    for row in zip(*y,strict=True))


def timed(f,*args):
    start = now()
    value = f(*args)
    return now()-start,value


def one(task,verify,receiver):
    base,change = [data(task+i) for i in ("0","1")]
    a = tuple(r.x for r in base)
    need(a==tuple(r.x for r in change))
    other = tuple(tuple(list(row)) for row in a)
    pre,(d,q,z) = timed(prepare,a)
    made,table = timed(build,z,d)
    blob = b"".join(table)
    checked,accept = timed(receiver,other,40,q,d,blob)
    need(len(blob)==393216)
    bad = blob[:-1]+bytes([blob[-1]^1])
    fails = reject(receiver,(other,40,q,d,bad))
    x = np.asarray(a,dtype=np.float64)/S
    # Full column sweep for direct SVD as a separate numerical comparison.
    all_y = np.asarray([[4 if j>>i&1 else -4 for j in range(256)] for i in range(8)])
    def solve(y):
        u,s,v = np.linalg.svd(x,full_matrices=False)
        return ((v.T/s)@(u.T@y)).T.astype("<f4").tobytes()
    all_svd = solve(all_y)
    neq = int((np.frombuffer(all_svd,"<u4")!=np.frombuffer(blob,"<u4")).sum())
    def experiment(rows):
        state = State.clean(rows)
        ev = evidence(state)
        y = ev[1]
        wire = ev[-1]
        array = np.asarray(y,dtype=np.float64)
        need(send(table,y)==wire and accept.check(other,y,40,wire))
        def sender():
            return send(table,y)
        def receipt():
            return accept.check(other,y,40,wire)
        def lookup():
            return {r.key:r.y for r in rows}
        def svd():
            return solve(array)
        def full():
            return verify(other,*ev[1:])
        def both():
            return accept.check(other,y,40,sender())
        methods = [lookup,svd,sender,receipt,full,both]
        runs = {f.__name__:[] for f in methods}
        mismatches = 0
        for i in range(15):
            pos = i%len(methods)
            for f in methods[pos:]+methods[:pos]:
                ns,v = timed(f)
                if f==lookup:
                    need(tuple(v.values())==y)
                elif f==svd:
                    mismatches += int(v!=wire)
                elif f==sender:
                    need(v==wire)
                else:
                    need(v is True)
                if i>=3:
                    runs[f.__name__].append(ns)
        mid = {k:median(v) for k,v in runs.items()}
        saving = mid["svd"]+mid["full"]-mid["both"]
        def outlay(t):
            return int(t//saving)+1 if saving>0 else None
        return dict(medians=mid,samples=runs,wire=len(wire),svd_misses=mismatches,
                    break_even=outlay(pre+made+checked),receiver_only=(
                    int(checked//(mid["full"]-mid["receipt"]))+1
                    if mid["full"]>mid["receipt"] else None))
    original = experiment(base)
    corrected = experiment(change)
    # Eight distinct authorized fixture positions, change one binary output or one class.
    for i,r in enumerate(base):
        v = list(r.y)
        if task=="semantic":
            v[i] *= -1
        else:
            j = (i%4)*7
            k = j+v[j:j+7].index(4)
            v[k] = -4
            v[j+(k-j+1)%7] = 4
        new = r._replace(y=tuple(v),source="offline-counterfactual")
        s = State.clean(base).correct(i,new)
        y = tuple(r.y for r in s.rows)
        raw = send(table,y)
        need(raw==s.wire() and accept.check(other,y,40,raw))
        fails += reject(accept.check,(other,tuple(r.y for r in base),40,raw))
        fails += reject(accept.check,(other,y,40,bytes([raw[0]^1])+raw[1:]))
        fails += reject(accept.check,(other[:i]+other[i+1:],y[:i]+y[i+1:],40,raw))
        fake = list(other[i])
        fake[0] += 1
        fails += reject(accept.check,(other[:i]+(tuple(fake),)+other[i+1:],y,40,raw))
    need(fails==33)
    return dict(pre_ns=pre,build_ns=made,check_ns=checked,bytes=len(blob),
                witness_magnitude_bits=d.bit_length()+sum(abs(v).bit_length() for r in q for v in r),
                digest=sha256(blob).hexdigest(),different_svd_words=neq,rejected=fails,
                original=original,corrected=corrected)


if __name__=="__main__":
    pins,verify,receiver = load(Path(sys.argv[1]))
    result = {t:one(t,verify,receiver) for t in ("semantic","skill")}
    print(json.dumps(dict(pins=pins,numpy=np.__version__,result=result),sort_keys=True,separators=(",",":")))
