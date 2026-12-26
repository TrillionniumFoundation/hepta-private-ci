"""Independent retained-row calculation, exact integer elimination and discrete evaluation."""
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys

import numpy as np

from choice_model import contrast
from federated_pack import split
from federated_peer import D,M,Q,L,MU,BITS,FINAL,SHIFT,nearest,digest,NSTAT
from method_data import join,relation
from method_model import sufficient
from prefix import require


def bareiss(a,b):
    n = len(b)
    require(len(a)==n and all(len(row)==n for row in a),"square")
    z = [[int(v) for v in row]+[int(c)] for row,c in zip(a,b,strict=True)]
    last = 1
    for k in range(n-1):
        pivot = z[k][k]
        require(pivot>0,"positive pivot")
        for i in range(k+1,n):
            mult = z[i][k]
            for j in range(k+1,n+1):
                q,r = divmod(z[i][j]*pivot-mult*z[k][j],last)
                require(r==0,"fraction-free elimination")
                z[i][j] = q
            z[i][k] = 0
        last = pivot
    det = z[-1][-2]
    require(det>0,"positive determinant")
    num = [0]*n
    for j in reversed(range(n)):
        rhs = z[j][n]*det-sum(z[j][k]*num[k] for k in range(j+1,n))
        num[j],r = divmod(rhs,z[j][j])
        require(r==0,"integral scaled solution")
    require(all(sum(int(x)*t for x,t in zip(row,num,strict=True))==int(y)*det
                for row,y in zip(a,b,strict=True)),"original equation")
    return num,det


def aggregate(raw,y):
    g,b = sufficient(raw,y)
    extra = contrast(raw,y)
    a = g+extra
    require(np.all(a%M==0),"integral contrasts")
    return a//M,b


def packet(s,b):
    return np.concatenate((s[np.triu_indices(D)],b)).astype("<i8").tobytes()


def reference(s,b,d):
    matrix = M*s[:d,:d]+MU*np.eye(d,dtype=np.int64)
    rhs = b[:d]*Q
    num,det = bareiss(matrix.tolist(),rhs.tolist())
    q = [nearest(k<<FINAL,det) for k in num]
    tie = sum((abs(k)<<(FINAL+1))%(2*det)==det for k in num)
    require(max(map(abs,q))<2**52,"representable")
    word = pack(f"<{d}q",*q)
    return q,dict(digest=digest(word),ties=tie,determinant_bits=det.bit_length())


def run(root,staged,folder,out):
    out.mkdir(exist_ok=False)
    tape,assigned = split(root,staged,folder)
    rel = relation(tape.catalog)
    parts = []
    result = dict(parts=[],models={},retained={})
    for i in range(4):
        take = assigned==i
        z = join(tape.base[take],rel,tape.prev[take])
        s,b = aggregate(z,tape.label[take])
        del z
        parts.append((s,b))
        data = packet(s,b)
        require(len(data)==NSTAT*8,"length")
        (out/f"stats{i}").write_bytes(data)
        result["parts"].append(digest(data))
    params = {}
    for i in (-1,0,1,2,3):
        take = assigned!=i
        z = join(tape.base[take],rel,tape.prev[take])
        s,b = aggregate(z,tape.label[take])
        del z
        for j,x in enumerate((s,b)):
            require(np.array_equal(x,sum(p[j] for t,p in enumerate(parts) if t!=i)),"independent retain")
        label = "all" if i<0 else f"drop{i}"
        result["retained"][label] = dict(n=int(take.sum()),digest=digest(packet(s,b)))
        for d in (D,D-10):
            key = label+"_"+str(d)
            q,result["models"][key] = reference(s,b,d)
            params[key] = np.array(q,np.int64)
    np.savez(out/"words.npz",**params)
    return result


if __name__=="__main__":
    print(json.dumps(run(*(Path(v) for v in sys.argv[1:])),sort_keys=True,indent=2))
