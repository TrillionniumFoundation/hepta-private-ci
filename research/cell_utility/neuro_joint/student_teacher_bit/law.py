"""Exact count distribution for a single device and the conditional count of peer flags."""
from fractions import Fraction as Q
from math import comb
from pathlib import Path
import json

from ..student_teacher_exchange import generator as g

b,x,t,m,check,np = g.b,g.x,g.t,g.m,g.check,g.np
k = b.k
HERE = Path(__file__).parent
BASE = b.q.p.prior.BASE
D = sum(BASE)
BANDS = t.t.INTERVALS
PEERS = m.P-1
WORDS = m.B+1
UNIT = 1<<32
PRECISION = 1<<64
FILES = ("__init__.py","PLAN.md","law.py","solve.py","test_law.py",
         "../student_teacher_exchange/PLAN.md","../student_teacher_exchange/generator.py",
         "../student_teacher_exchange/projection.json","../student_teacher_empirical/prior.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def probabilities():
    source = json.loads((g.HERE/"projection.json").read_bytes())
    check(source["files"]==g.identity())
    den,cdf = g.tables(source)
    check(x.digest(cdf.astype("<u8").tobytes())==source["cumulative"])
    edges = np.zeros((96,132,6),dtype=np.int64)
    edges[:,:,1:5] = cdf[:96]
    edges[:,:,5] = den
    rows = np.diff(edges,axis=2)
    divisor = int(np.gcd.reduce(rows.ravel()))
    check((rows>=0).all() and (rows.sum(axis=2)==den).all() and den%divisor==0)
    return den//divisor,(rows//divisor).tolist()


def histogram(weights,den,n):
    teachers = len(weights)
    check(all(min(v)>=0 and sum(v)==den and len(v)==5 for v in weights))
    moves = [tuple(((j+1+symbol)%teachers,int(symbol==6),mass)
                   for symbol,mass in zip(x.ALPHABET,row,strict=True) if mass)
             for j,row in enumerate(weights)]
    # Uniform initial teacher. At every step the row index is the number of exclusive colors.
    rows = [[1]*teachers]
    for step in range(n):
        nxt = [[0]*teachers for _ in range(step+2)]
        for colors,row in enumerate(rows):
            for j,v in enumerate(row):
                if v:
                    for after,hit,w in moves[j]:
                        nxt[colors+hit][after] += v*w
        rows = nxt
    result = list(map(sum,rows))
    check(sum(result)==teachers*den**n)
    return result


def binomial(n,p,den):
    check(0<=p<=den)
    return [comb(n,i)*p**i*(den-p)**(n-i) for i in range(n+1)]


def convolve(first,second):
    data = [0]*(len(first)+len(second)-1)
    for i,v in enumerate(first):
        if v:
            for j,w in enumerate(second):
                data[i+j] += v*w
    return data


def peer_law(theta,den):
    check(len(theta)==96 and all(0<=v<=den for v in theta))
    groups = []
    for left,right in BANDS:
        terms = [binomial(16,v,den) for v in theta[left:right]]
        groups.append([sum(row) for row in zip(*terms,strict=True)])
    weight = sum(v*w for v,w in zip(theta,BASE,strict=True))
    independent = binomial(PEERS,weight,D*den)
    common = D**PEERS
    total = 3*(D*den)**PEERS
    result = []
    for index,(left,right) in enumerate(BANDS):
        i,j = [v for v in range(3) if v!=index]
        others = convolve(groups[i],groups[j])
        count = (BANDS[i][1]-BANDS[i][0])*(BANDS[j][1]-BANDS[j][0])
        check(common%count==0)
        for z in range(left,right):
            hidden = convolve(others,binomial(15,theta[z],den))
            same = binomial(PEERS,theta[z],den)
            mass = [same_v*common+hidden_v*(common//count)+ind_v
                    for same_v,hidden_v,ind_v in zip(same,hidden,independent,strict=True)]
            check(sum(mass)==total)
            result.append(mass)
    return total,result


def risk(hist,den,law,normalizer):
    check(len(hist)==len(law)==96)
    nodes = weights = 0
    projected = [[a*w for a,w in zip(column,BASE,strict=True)] for column in zip(*hist,strict=True)]
    check(sum(map(sum,projected))==den*D)
    # Bound each term of the posterior squared mean separately before summing.
    scale = normalizer*den*D*256**2
    for terms in zip(*law,strict=True):
        for device in projected:
            mass = [u*v for u,v in zip(device,terms,strict=True)]
            total = sum(mass)
            if total:
                numerator = sum(i*w for i,w in enumerate(mass))
                weights += (numerator*numerator*PRECISION)//(total*scale)
                nodes += 1
    second = Q(sum(z*z*w for z,w in enumerate(BASE)),D*256**2)
    return second-Q(weights+nodes,PRECISION),second-Q(weights,PRECISION)


def limits(hist,den):
    # Couple each approximating Bernoulli with its exact conditional law.
    variation = Q(PEERS,2*UNIT)*Q(95,256)**2
    baseline = risk(hist,den,[[1]]*96,1)
    estimates = {}
    for threshold in range(1,WORDS):
        theta = [(2*sum(row[threshold:])*UNIT+den)//(2*den) for row in hist]
        norm,law = peer_law(theta,UNIT)
        low,high = risk(hist,den,law,norm)
        estimates[threshold] = (low-variation,high+variation)
    chosen = min(estimates,key=lambda i:estimates[i][1])
    margin = min(v[0] for i,v in estimates.items() if i!=chosen)-estimates[chosen][1]
    return baseline,estimates,chosen,margin


def encode(law):
    # Relative to a common scale at each observed peer count.
    data = []
    for row in zip(*law,strict=True):
        high = max(row)
        check(min(row)>0)
        pairs = []
        for v in row:
            d = high.bit_length()-v.bit_length()+63
            term = (v<<d)//high
            check(1<<62<=term<1<<64 and d<1<<16)
            pairs.append((term,d))
        data.append(pairs)
    return data


def restore(data):
    check(len(data)==48 and all(len(row)==96 for row in data))
    mantissa = np.asarray([[v for v,d in row] for row in data],dtype=np.uint64)
    scale = np.asarray([[d for v,d in row] for row in data],dtype=np.int32)
    table = np.ldexp(mantissa.astype(k.F),-scale)
    check(table.min()>0 and (table.max(axis=1)==1).all())
    return table
