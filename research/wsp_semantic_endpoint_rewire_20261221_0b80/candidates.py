"""Frozen semantic endpoint rewires; no labels, fitting, or oracle input."""
import math, struct
NAMES=('A_submit_label','B_terminal_Q')
def need(ok,msg):
    if not ok: raise ValueError(msg)
def first_legal(q,mask):
    need(len(q)==len(mask)==6 and any(mask),'action axes')
    a=next(i for i,x in enumerate(mask) if x)
    for i in range(a+1,6):
        if mask[i] and q[i]>q[a]: a=i
    return a
def apply(parent_row,parent_action,mask):
    need(len(parent_row)==400,'original50 F64 row')
    q=list(struct.unpack('<6d',parent_row[:48]))
    need(all(math.isfinite(v) for v in q),'finite Q')
    need(first_legal(q,mask)==parent_action,'parent action identity')
    p=struct.unpack_from('<d',parent_row,384)[0]
    need(math.isfinite(p) and 0<=p<=1,'probability domain')
    a=parent_action
    if a in (4,5):
        need(mask[4] and mask[5],'both submit labels legal')
        a=5 if p>0.5 else 4
    twice=2.0*p
    q[4]=1.0-twice
    q[5]=twice-1.0
    qb=struct.pack('<6d',*q)
    need(qb[:32]==parent_row[:32],'unchanged Q0..3 bytes')
    return a,first_legal(q,mask),p,qb,struct.pack('<4d',p,twice,q[4],q[5])
