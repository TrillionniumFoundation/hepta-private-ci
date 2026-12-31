"""A finite proof for a continuous prior, reliability and hazard family."""
from pathlib import Path
from fractions import Fraction as F
from math import floor,ceil
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_tail import raw,layers,SELECT,need,sha,poly,at,S
from r11_case import validate
from r11_partition import boxes,batch,bound
from r11_guard import LEFT,RIGHT,RATE
from r11_box import encode
def pieces():
    for i,t in enumerate(boxes()):
        if i!=4:yield t;continue
        (a,b),(c,d)=t
        mid=(a+b)/2;center=(c+d)/2
        for u in ((a,mid),(mid,b)):
            for v in ((c,center),(center,d)):yield u,v
def summary(active,before):
    z=layers(active,before)
    rows=[]
    for box in pieces():
        C=batch(z,box)
        q=bound(C,box,LEFT,RIGHT,RATE)
        q['box']=[[encode(x)for x in pair]for pair in box]
        rows.append(q)
        print(len(active),len(rows),q['drift']['net_lower'],q['drift']['conditional_upper'],file=sys.stderr,flush=True)
    p=F(4,5);h=F(9,50)
    def evaluate(obj):
        low,hi=poly(obj)[:2]
        return [floor(S*at(low,p,h)),ceil(S*at(hi,p,h))]
    selected=all(q['drift']['passed']for q in rows)
    return dict(net_floor=min(q['drift']['net_lower']for q in rows),passed=selected,
             max_harm=max(q['drift']['conditional_upper']for q in rows),
             stationary=evaluate(z[0]),hold=evaluate(z[1]),flip=evaluate(z[2]),pieces=rows)
def main():
    original=validate(SELECT)
    need(sha((json.dumps(original,indent=1,sort_keys=True)+'\n').encode())==
         '53b4daf8ef9123b696c07f6d8e1a9c20b531f17627c03e4062645ce40db81bcc','stationary proof')
    v,w=[summary(ids,t)for ids,t in raw(SELECT)]
    need(v['passed']and w['passed'],'uniform transfer')
    need(w['hold'][1]<0<w['stationary'][0],'last transition counterexample')
    return dict(toggles=SELECT,original=original,expanded=dict(scale=S,rate=RATE,
          terminal=[encode(LEFT),encode(RIGHT)],vs_r10=v,vs_r9=w))
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
