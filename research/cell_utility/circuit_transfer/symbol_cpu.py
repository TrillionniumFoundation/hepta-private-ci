"""Full-space NumPy check on a separate CPU using public symbolic statistics."""
from hashlib import sha256
from itertools import product
import base64
import json
import sys

import numpy as np

import symbol_cell as sc


def assign(names):
    used,pending = {},[]
    for name in sorted(set(names)):
        candidate = sha256(("tool-bin-1/"+name).encode()).digest()[0]&63
        if candidate in used:
            pending.append(name)
        else:
            used[candidate] = name
    for name in pending:
        used[next(i for i in range(64) if i not in used)] = name
    return {name:i for i,name in used.items()}


def independent(blocks):
    outputs = set()
    terms = []
    for (key,n,names,idx,targets,data) in blocks:
        terms.extend(names)
        outputs.update(names[t-14] for t in targets if t>=14)
    output = list(sc.OLD)+sorted(outputs)
    coord = assign(terms)
    g = np.zeros((257,257),np.int64)
    h = np.zeros((257,len(output)),np.int64)
    for key,n,names,idx,targets,data in blocks:
        local = [coord[name] for name in names]
        table = [*range(65),*[65+k for k in local],*([-1]*(64-len(names))),
                 *[129+k for k in local],*([-1]*(64-len(names))),*range(193,257)]
        dest = [table[j] for j in idx]
        dest_y = [t if t<14 else output.index(names[t-14]) for t in targets]
        sc.check(min(dest)>=0,"row")
        d = len(idx)
        m = d*(d+1)//2
        mat = np.zeros((257,257),np.int64)
        i,j = np.triu_indices(d)
        mat[np.take(dest,i),np.take(dest,j)] = data[:m]
        g += mat+mat.T-np.diag(mat.diagonal())
        h[np.ix_(dest,dest_y)] += np.reshape(data[m:],(d,len(dest_y)))
    a = g+4*np.eye(257,dtype=np.int64)
    q = np.rint(np.linalg.solve(a,h)*2**24).astype(np.int64)
    residual = a@q-h*(2**24)
    sc.check(abs(q).max()<=8*(2**24) and abs(residual).max()<=2**18
             and (residual**2).sum()<=2**36,"residual")
    return seal(g,h,coord,output,q)


def seal(g,h,coord,output,q):
    receipt = sha256(sc.compact([coord,list(output)]))
    for a in (g,h,q):
        receipt.update(a.astype("<i8").tobytes())
    return receipt.hexdigest()


def repeat(records):
    indexed = {}
    for group in records:
        for k,*_,blob in group:
            d = sc.parse(sc.inflate(base64.b64decode(blob,validate=True)))
            sc.check(k==d[0] and k[3]==0 and tuple(k[:3]) not in indexed,"identity")
            indexed[tuple(k[:3])] = d
    sc.check(len(indexed)==96,"reports")
    receipts = {}
    for f,b,m in product(range(6),(1,4),range(1,16)):
        selected = [indexed[f,i,j] for j in range(b) for i in reversed(range(4)) if m&(1<<i)]
        receipts["%d/%d/%d"%(f,b,m)] = independent(selected)
    return receipts


if __name__=="__main__":
    print(json.dumps(repeat(json.load(sys.stdin)),sort_keys=True))
