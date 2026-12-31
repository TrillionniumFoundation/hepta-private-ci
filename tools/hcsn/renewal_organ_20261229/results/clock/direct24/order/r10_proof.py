"""Check a fixed rational dual using no numerical optimizer."""
from pathlib import Path
from fractions import Fraction as F
from math import ceil
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_separate import input_data,evaluate,need,S,T,LOCK
WEIGHTS=((1333946,73883),(683309,54036),(484049,51769))
def main():
    data=input_data()
    seed,p,q,rows=data
    need(len(rows)==688 and all(min(r)>=0 for r in rows),'joint cells')
    results=[]
    for k,(ws,wh)in enumerate(WEIGHTS,1):
        event=evaluate(data,F(ws,10**6),F(wh,10**6),k)
        # Independent integer multiplication of all three pointwise inequalities.
        budget=ws*sum(p[:k])+wh*sum(q[:k])+10**6*seed
        lhs=sum(min(ws*x+wh*y,10**6*z)for x,y,z in rows)
        need(1000*lhs*budget.denominator>T*budget.numerator and event['gap']>0,'separator')
        results.append(event)
    return dict(fixed=LOCK,disagreements=len(rows),long55=[ceil(S*x)for x in p],
        long_hazard=[ceil(S*x)for x in q],seed_ceiling=ceil(S*seed),results=results)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
