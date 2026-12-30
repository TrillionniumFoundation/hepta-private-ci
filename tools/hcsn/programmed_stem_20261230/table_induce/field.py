"""One-of-K field program edits, using the previous natural-language reader as fallback."""
from pathlib import Path
import json,sys,tempfile
from hashlib import sha256
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
import numpy as np

ROOT=Path(__file__).resolve().parent
LOCK=(ROOT/'FROZEN.json').read_bytes()
for path,v in json.loads(LOCK).items():
    if sha256((ROOT/path).read_bytes()).hexdigest()!=v:
        raise ValueError('unrecognized induction artifact')
sys.path.insert(0,str(ROOT.parent/'table_reason'))
from core import (Engine,Table,Grid,Request,terms,lemma,Skip,fallback,need,cast,
                  exact_set,normalize,digest,synthetic_reason)
tempfile.tempdir=str(ROOT)
SETTINGS=json.loads((ROOT/'WORKBOOK.json').read_bytes())
OPS=SETTINGS['programs']
TERMS=[tuple(map(terms,x.split(';'))) for x in SETTINGS['roles']]
DENY=set(SETTINGS['deny'].split())
SHAPE=len(TERMS),len(OPS)


def output_set(answer):
    return exact_set(answer) if answer else None


def identity(w):
    need(w.dtype==np.int8 and w.shape==SHAPE)
    need(not w[:,0].any() and ((w==0)|(w==SETTINGS['excitation'])).all())
    need((np.count_nonzero(w,axis=1)<=1).all())
    return sha256(w.tobytes(order='C')).hexdigest()


def zero():
    return np.zeros(SHAPE,dtype=np.int8)


def authored(fields):
    w=zero()
    for i,k in enumerate(fields):
        if k:w[i,k]=SETTINGS['excitation']
    identity(w)
    return w


def locate(q):
    for seat,phrases in enumerate(TERMS):
        for p in phrases:
            for i in range(len(q)-len(p)+1):
                if q[i:i+len(p)]==p:return seat,i+len(p)-1
    return -1,-1


def restricted(request):
    # Keep original proposals if there is evidence of an implicit or explicit restriction.
    if request.conditions:return 'old_predicate'
    if request.anchors:return 'entity'
    text=' '+' '.join(request.q)+' '
    for phrase in SETTINGS['contexts']:
        text=text.replace(' '+phrase+' ',' ')
    if DENY&set(text.split()):return 'relation'
    if any(t.isdigit() for t in request.q):return 'number'
    return None


def bindings(request):
    weights=SETTINGS['topic']
    g=request.grid
    hits=[]
    for j,positions in enumerate(request.hits):
        if positions:
            i=min(positions)
            s=weights['early']/(i+1)+weights['previous']*(j==request.col)
            hits.append((i,-s,j))
    if not hits:return -1,-1
    p=min(hits)[2]
    numeric=[(a,b-weights['real'],j) for a,b,j in hits if g.types[j]=='real']
    k=min(numeric)[2] if numeric else -1
    return p,k


def library(g,p,k):
    values=[None]*len(OPS)
    if p<0:return values
    col=[z[p] for z in g.rows]
    if any(not t.strip() for t in col):return values
    counts=Counter(cast(v,'text') for v in col)
    greatest=max(counts.values())
    values[1]=[Fraction(len(col))]
    values[2]=[col[0]]
    values[3]=[col[-1]]
    values[4]=[Fraction(len(counts))]
    values[5]=[t for t,v in counts.items() if v==greatest]
    if k>=0:
        nums=g.values.column(k)
        hi,lo=max(nums),min(nums)
        values[6]=[v for v,n in zip(col,nums) if n==hi]
        values[7]=[v for v,n in zip(col,nums) if n==lo]
        values[8]=[sum(nums,Fraction())]
        values[9]=[values[8][0]/len(nums)]
        values[10]=[hi-lo]
    return values


@dataclass
class Example:
    old:object
    seat:int
    at:int
    length:int
    deny:object
    outputs:list


def encode(m,g,text):
    q=terms(text)
    if not 1<=len(q)<=SETTINGS['max_words'] or len(text)>4096:
        return Example(None,-1,-1,0,'invalid',[None]*len(OPS))
    col,_,_,ops=m.joint.operators(text,g.h,g.types)
    prior=m.joint.reader.extract(text,g.h,g.types,ops[1],col,g.index,'hia48')
    task=Request(text,g,prior)
    role=m.router.route(m.router.encode(q),'hia48')
    try:old=task.resolve(role,'clock')
    except Skip:old=fallback(g,prior)
    seat,pos=locate(q)
    if seat<0:return Example(old,-1,-1,len(q),'no_role',[None]*len(OPS))
    p,k=bindings(task)
    return Example(old,seat,pos,len(q),restricted(task),library(g,p,k))


def choose(head,x,w,protect=True):
    if x.seat<0 or (protect and x.deny):return 0
    a=np.zeros((x.length,len(OPS)),dtype=np.int64)
    a[0,0]=SETTINGS['bias']
    a[x.at]+=w[x.seat].astype(np.int64)
    return head.read(a,'hia48')


def execute(x,k):
    if k and x.outputs[k] is not None:return x.outputs[k]
    return x.old


def direct(x,plan,protect=True):
    if x.seat<0 or (protect and x.deny):return 0
    return plan[x.seat]


def environments(books,m):
    for h,rows,qa in books:
        grid=Grid(h,rows)
        yield [(encode(m,grid,q),output_set(label)) for q,label in qa]


def correct(answer,label):
    return bool(answer and output_set(answer)==label)
