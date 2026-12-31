"""Pure Python integer replay of cardinality trees, independently of LP search."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r7_core as c
import r7_verify as audit
from r7_core import need,sha
RATE=10**12
def outer(M,b):
    def up(x):
        q,r=divmod(x*RATE,c.N)
        return q+int(bool(r))
    return [[up(x)for x in row]for row in M],[a*RATE//c.N for a in b]
def subtract(U,v,index):
    return [x-sum(row[j]for j in index)for row,x in zip(U,v)]
def replay(U,v,cols,k,node):
    need(type(node)is list and len(node)in(1,2,4),'node')
    y=node[0]
    need(type(y)is list and len(y)==len(U)and all(type(q)is int and q>=0 for q in y),'multiplier')
    active=[(q,row)for q,row in zip(y,U)if q]
    target=sum(a*q for a,q in zip(v,y))
    score={j:sum(q*row[j]for q,row in active)for j in cols}
    order=sorted([x for x in score.values()if x>0],reverse=True)+[0]*(k+1)
    ub=sum(order[:k])
    if ub<target:
        need(len(node)==1,'leaf');return 1
    need(k>0,'empty case not excluded')
    forced=set();rest=[]
    for j,a in score.items():
        missing=(a>order[k]and ub-a+order[k]<target)
        selected=(a+ub-order[k-1]>=target)
        if missing:
            need(selected,'inconsistent cuts')
            forced.add(j)
        elif selected:rest.append(j)
    if len(forced)>k:
        need(len(node)==1,'forced overflow');return 1
    k-=len(forced)
    v=subtract(U,v,forced)
    if len(node)==2:return 1+replay(U,v,rest,k,node[1])
    need(len(node)==4 and type(node[1])is int and node[1]in rest and k>0,'split')
    j=node[1];rest.remove(j)
    return 1+replay(U,v,rest,k,node[2])+replay(U,subtract(U,v,[j]),rest,k-1,node[3])
def test(case,ok,budgets):
    W=c.initial()
    rows=[]
    for row,ks in zip(ok,budgets,strict=True):
        low=row['dual']['lower_bound'];high=len(row['check']['flips'])
        receipt=[]
        if ks:
            M,b=case.constraint(W,row['ppm'],row['slack'])
            U,v=outer(M,b)
            for k in ks:
                need(low<=k<high,'redundant or invalid size')
                raw=(HERE/('r7_card%d.json'%k)).read_bytes()
                t=json.loads(raw)
                need(t['k']==k,'cardinality')
                n=replay(U,v,range(c.f.SIZE),k,t['proof'])
                need(t['n']==n,'node count')
                receipt.append(dict(k=k,n=n,sha256=sha(raw)))
                low=k+1
        rows.append(dict(ppm=row['ppm'],before=sha(W),lower=low,upper=high,trees=receipt))
        W=c.apply(W,row['check']['flips'])
    return rows
def main():
    case=c.Case()
    ok,_,_=audit.verify(case)
    return test(case,ok,[(),(25,),(6,)])
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
