"""Read-only parent with an append-only stack of signed bipolar ReLU detectors."""
import base64,struct,json,hashlib
from dataclasses import dataclass
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'field_fusion'))
import deploy
N=179
Q=1<<20
LIMIT=1441*Q*Q
MAGIC=b'HCFCLO1\0'
HEADER=struct.Struct('<8sHH')
UNIT=struct.Struct('<b3h')
def check(literal):
    if type(literal)!=tuple or not 1<=len(literal)<=3:raise ValueError('arity')
    if not all(type(v)==int and 1<=abs(v)<=N for v in literal):raise ValueError('column')
    if list(map(abs,literal))!=sorted(set(map(abs,literal))):raise ValueError('noncanonical order')
def response(keys,bits):
    # k sparse +/-1 weights, bias 1-k. The result is exactly 0 or 1 on bipolar inputs.
    raw=1-len(keys)
    for v in keys:
        x=2*((bits>>(abs(v)-1))&1)-1
        raw+=x if v>0 else -x
    return max(0,raw)

@dataclass(frozen=True)
class Child:
    rows:tuple=()
    def __post_init__(self):
        if type(self.rows)!=tuple or len(self.rows)>32:raise ValueError('capacity')
        seen=set()
        for j,(sign,keys) in enumerate(self.rows):
            check(keys)
            if keys in seen:raise ValueError('duplicate')
            seen.add(keys)
            if type(sign)!=int or sign not in (-1,1) or (sign==1 and j!=len(self.rows)-1):
                raise ValueError('child direction')
    def bud(self,keys):
        return Child(self.rows+((1,keys),))
    def differentiate(self):
        if not self.rows or self.rows[-1][0]!=1:raise ValueError('no neutral child')
        return Child(self.rows[:-1]+((-1,self.rows[-1][1]),))
    def undo(self):
        if not self.rows:raise ValueError('empty')
        return Child(self.rows[:-1]) if self.rows[-1][0]==1 else Child(self.rows[:-1]+((1,self.rows[-1][1]),))
    def binary(self):
        return HEADER.pack(MAGIC,N,len(self.rows))+b''.join(UNIT.pack(g,*keys,*([0]*(3-len(keys)))) for g,keys in self.rows)
    def score(self,before,bits):
        if type(before)!=int or not -LIMIT<=before<=LIMIT or before==0:raise ValueError('parent logit')
        if type(bits)!=int or not 0<=bits<1<<N:raise ValueError('sensor domain')
        value=before
        for sign,keys in self.rows:
            gate=response(keys,bits)
            # Positive activation splits into residual and child. Negative inputs never move.
            fork=max(0,value-LIMIT*(1-gate))
            value=(value-fork)+sign*fork
        return value

def parse(blob):
    if type(blob)!=bytes or len(blob)<HEADER.size:raise ValueError('truncated')
    word,d,n=HEADER.unpack_from(blob)
    if word!=MAGIC or d!=N or n>32 or len(blob)!=HEADER.size+n*UNIT.size:raise ValueError('header')
    rows=tuple((sign,tuple(i for i in columns if i)) for sign,*columns in UNIT.iter_unpack(blob[HEADER.size:]))
    obj=Child(rows)
    if obj.binary()!=blob:raise ValueError('noncanonical')
    return obj
def load(name='joint'):
    doc=json.loads((D/'CHILDREN.json').read_bytes())
    if doc['parent']!=deploy.RELEASE:raise ValueError('wrong release')
    return parse(base64.b64decode(doc['arms'][name],validate=True))
def decide(obs,bits,parent,child):
    if obs is None:return False
    if hashlib.sha256(parent.binary()).hexdigest()!=deploy.RELEASE:raise ValueError('wrong parent')
    v=deploy.score(obs,parent)
    if v==0:raise ValueError('unqualified tie')
    return child.score(v,bits)>0
