"""Two independent DP representations, candidate strings and interval counts."""
from pathlib import Path
from functools import lru_cache
from hashlib import sha256
from time import perf_counter_ns as wall,thread_time_ns as cpu
from math import comb
import json,sys,random
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from threshold11 import split,Threshold

@lru_cache(None)
def possible(left,a,right,h):
    # B^left A^a B^right. By exchanging the endpoints this triple is symmetric.
    n=left+a+right
    if n<=1:return True
    if h==0 or n+h*a>2**h:return False
    for k in range(1,n):
        aa=min(a,max(0,k-left))
        l=min(k,left);r=max(0,k-left-a)
        if k+(h-1)*aa+(a-aa)>2**(h-1):continue
        if n-k+(h-1)*(a-aa)+aa>2**(h-1):continue
        if possible(l,aa,r+(a-aa),h-1) and possible(left-l+aa,a-aa,right-r,h-1):return True
    return False
def need(ok):
    if not ok:raise ValueError('check failed')
def leaf(z):return -1-z
def lookup_table(n,new):
    table=[]
    def node(key,left,right):
        table.append((key,left,right))
        return len(table)-1
    @lru_cache(None)
    def old(lo,hi,used):
        if lo+1==hi:return leaf(lo)
        k=(lo+hi)//2
        l,r=old(lo,k,used),old(k,hi,used)
        # A disagreement consumes the sole error. A second disagreement cannot occur.
        third=node(k,old(lo,k,True),old(k,hi,True))
        return node(k,node(k,l,third),node(k,third,r))
    def adaptive(keys,s,h):
        if len(keys)==1:return leaf(keys[0])
        k=split(s,h)
        l=adaptive(keys[:k]+tuple(x for x,t in zip(keys[k:],s[k:]) if t=='A'),
                   s[:k]+'B'*s[k:].count('A'),h-1)
        r=adaptive(tuple(x for x,t in zip(keys[:k],s[:k]) if t=='A')+keys[k:],
                   'B'*s[:k].count('A')+s[k:],h-1)
        return node(keys[k],l,r)
    root=adaptive(tuple(range(n)),'A'*n,11) if new else old(0,n,False)
    return root,tuple(table)
def recover(code,reply):
    ptr,table=code
    while ptr>=0:
        k,left,right=table[ptr]
        bit=reply(k)
        if type(bit) not in (bool,int) or bit not in (0,1):raise ValueError('binary expected')
        ptr=right if bit else left
    return -1-ptr
def inspect(n,program):
    records=[]
    for v in range(n):
        for fault in range(16):
            history=[]
            def reply(k):
                history.append(k)
                return (v>=k)^(fault==len(history))
            need(recover(program,reply)==v)
            records.append(len(history))
    return dict(minimum=min(records),maximum=max(records),nodes=len(program[1]),sum=sum(records),
                paths=len(records),digest=sha256(bytes(records)).hexdigest())
def proof():
    answers={}
    for n in (128,142,143):
        a=split('A'*n,11) is not None
        b=possible(0,n,0,11)
        need(a==b==(n<=142))
        answers[n]=a
    need(not possible(0,128,0,10))
    return dict(feasible=answers,states=possible.cache_info().currsize,
                old128=inspect(128,lookup_table(128,False)),
                new128=inspect(128,lookup_table(128,True)),
                new142=inspect(142,lookup_table(142,True)))
if __name__=='__main__':print(json.dumps(proof(),sort_keys=True,indent=1))
