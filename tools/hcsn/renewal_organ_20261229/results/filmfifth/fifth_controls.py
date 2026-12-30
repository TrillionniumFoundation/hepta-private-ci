"""Exhaustive small-frame marginal checks. No real draws or labels."""
from pathlib import Path
import sys,os,json
from itertools import combinations
from collections import Counter
from fractions import Fraction
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fifth_frame import bounds,arrange
from fifth_draw import unrank,need
def check():
    checked=0
    for n in range(6,14):
        for width in (2,3):
            for count in range(1,n//width+1):
                seen=Counter();runs=0
                for r in range(n):
                    for groups in combinations(range(n//width),count):
                        chosen=[(r+width*t+j)%n for t in groups for j in range(width)]
                        need(len(set(chosen))==len(chosen))
                        seen.update(chosen);runs+=1
                need(set(seen)==set(range(n)))
                need(all(Fraction(v,runs)==Fraction(count*width,n)for v in seen.values()))
                checked+=1
    source={}
    for h,n in enumerate((527,771,831),1):
        source[h]=[(j,3*j,3*j+3,None)for j in range(n)]
    bound=bounds(source)
    for tape in ([0]*len(bound),[x-1 for x in bound],[x//3 for x in bound]):
        chosen,requests=arrange(source,tape)
        need(len(set(chosen))==1536 and len(requests)>=96)
        need(Counter(h for h,j in chosen)==Counter({1:512,2:512,3:512}))
        need(sum(b-a for _,a,b,_ in requests)==3*1536)
        need(set(chosen)=={(h,j)for h,_,_,items in requests for j,_ in items})
    return dict(synthetic_only=True,marginal_scenarios=checked,full_length_mocks=3)
if __name__=='__main__':print(json.dumps(check(),sort_keys=True))
