"""Sufficient statistics and a unique, independently verified normal-equation solution."""
from hashlib import sha256
import json

from collect_kernel import COUNT,D,U,need

EPOCHS = ("early","full","without_q")
VIEWS = ("terms","q")
ORDER = [(m,k) for m in VIEWS for k in EPOCHS]
UPPER = [(i,j) for i in range(D) for j in range(i,D)]


def body(x):
    return json.dumps(x,sort_keys=True,allow_nan=False,separators=(",",":")).encode()


def digest(x):
    return sha256(body(x)).hexdigest()


def features(row):
    need(len(row)==D and row[-1]==U and all(type(v) is int and abs(v)<=4*U for v in row),"coordinates")
    return row


def target(labels,epoch):
    need(epoch in EPOCHS and len(labels)==3 and all(type(y) is int and 0<=y<16 and
         y.bit_count()<=2 for y in labels),"teacher")
    need(len(set(labels)-{0})<=1,"conflicting actions")
    used = [labels[0],labels[2]] if epoch=="without_q" else labels
    return max(used)


def stats(rows,view,epoch):
    need(view in VIEWS and epoch in EPOCHS,"task")
    pairs = []
    for i,a,b,observed in rows:
        x = features(a if view=="terms" else b)
        y = target(observed,epoch)
        if y and (epoch!="early" or i<64):
            pairs.append((x,y))
    upper = [sum(x[i]*x[j] for x,y in pairs) for i,j in UPPER]
    rhs = [sum(x[i] for x,y in pairs if y>>j&1) for i in range(D) for j in range(4)]
    return upper+rhs


def recover(s,n):
    need(len(s)==COUNT and type(n) is int and 0<=n<=128,"matrix")
    a = [[0]*D for _ in range(D)]
    for (i,j),x in zip(UPPER,s[:len(UPPER)],strict=True):
        need(type(x) is int and abs(x)<=n*(4*U)**2 and (i!=j or x>=0),"gram")
        a[i][j] = a[j][i] = x
    need(a[-1][-1]%(U*U)==0 and a[-1][-1]<=n*U*U,"mass")
    total = a[-1][-1]//(U*U)
    b = [s[len(UPPER)+4*i:len(UPPER)+4*(i+1)] for i in range(D)]
    need(all(type(v) is int and abs(v)<=total*4*U for row in b for v in row),"actions")
    need(all(0<=x<=total*U and x%U==0 for x in b[-1]) and
         total*U<=sum(b[-1])<=2*total*U,"action mass")
    for i in range(D):
        need(a[i][i]<=total*(4*U)**2 and a[i][-1]%U==0,"diagonal")
        for j in range(i,D):
            need(a[i][j]**2<=a[i][i]*a[j][j],"pair Cauchy")
        for j in range(4):
            need(b[i][j]**2*U<=a[i][i]*b[-1][j],"label Cauchy")
    # Regularize once, never once per participant.
    for i in range(D):
        a[i][i] += 4*U*U
    return total,a,b


def solve(s):
    n,a,b = recover(s,128)
    t = [r+q for r,q in zip(a,b,strict=True)]
    prev = 1
    for k in range(D):
        diag = t[k][k]
        need(diag>0,"positive pivot")
        for i in range(k+1,D):
            mult = t[i][k]
            for j in range(k+1,D+4):
                t[i][j],rem = divmod(diag*t[i][j]-mult*t[k][j],prev)
                need(rem==0,"elimination")
            t[i][k] = 0
        prev = diag
    den = prev
    coeff = [[0]*4 for _ in range(D)]
    for i in reversed(range(D)):
        for c in range(4):
            subtotal = sum(t[i][j]*coeff[j][c] for j in range(i+1,D))
            coeff[i][c],rem = divmod(t[i][D+c]*den-subtotal,t[i][i])
            need(rem==0,"back substitution")
    for i in range(D):
        for j in range(4):
            need(sum(x*r[j] for x,r in zip(a[i],coeff,strict=True))==den*b[i][j],"reproduction")
    return n,den,coeff


def predict(den,coeff,queries):
    need(type(den) is int and den>0 and len(coeff)==D,"model")
    transposed = list(zip(*coeff,strict=True))
    need(len(transposed)==4,"outputs")
    decisions = []
    for x in queries:
        features(x)
        chosen = 0
        for k,w in enumerate(transposed):
            value = sum(v*t for v,t in zip(w,x,strict=True))
            chosen |= (2*value>=den)<<k
        decisions.append(format(chosen,"x"))
    return "".join(decisions)
