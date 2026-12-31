"""A precomputed enlarged terminal interval on the higher-hazard portion of the box."""
from pathlib import Path
from fractions import Fraction as F
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_uniform import SELECT,raw,layers,batch,bound,boxes,encode,need,S,RATE,RIGHT
HAZARD=F(15,100)
OFFSET=F(-30,1000)
def main():
    reports=[]
    for active,before in raw(SELECT):
        z=layers(active,before)
        rows=[]
        for p,h in boxes():
            if h[0]<HAZARD:continue
            C=batch(z,(p,h))
            info=bound(C,(p,h),OFFSET,RIGHT,RATE)
            info['box']=[[encode(u)for u in pair]for pair in (p,h)]
            rows.append(info)
            print(len(active),len(rows),info['drift']['net_lower'],info['drift']['conditional_upper'],file=sys.stderr,flush=True)
        reports.append(dict(minimum=min(t['drift']['net_lower']for t in rows),
               conditional=max(t['drift']['conditional_upper']for t in rows),pieces=rows))
    need(all(len(x['pieces'])==6 and all(z['drift']['passed']for z in x['pieces'])for x in reports),'widening')
    return dict(scale=S,rate=RATE,terminal=[encode(OFFSET),encode(RIGHT)],hazard=encode(HAZARD),
           vs_r10=reports[0],vs_r9=reports[1])
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
