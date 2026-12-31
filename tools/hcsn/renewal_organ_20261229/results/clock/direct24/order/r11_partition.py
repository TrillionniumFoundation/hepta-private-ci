"""Bounded terminal nonstationarity, jointly with adaptive changes at every step."""
from pathlib import Path
from fractions import Fraction as F
from math import ceil,floor
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r11_tail import layers,batch,raw,SELECT,BOX,S,need,robust
def boxes(na=2,nb=4):
    (p,q),(h,t)=BOX
    P=[p+(q-p)*i/na for i in range(na+1)]
    H=[h+(t-h)*i/nb for i in range(nb+1)]
    return [((P[i],P[i+1]),(H[j],H[j+1]))for i in range(na)for j in range(nb)]
def corners(layer,t):
    x,y=layer
    return [v+t*w for v,w in zip(x,y)]
def bound(controls,box,d0,d1,rate):
    (p0,p1),(h0,h1)=box
    need(F(-1,10)<d0<=0<=d1 and h1+d1<F(1,2),'terminal shift')
    def side(i,op):
        return op(op(corners(controls[i],d0)),op(corners(controls[i],d1)))
    v=dict(net=[floor(S*side(0,min))],repair_upper=ceil(S*side(2,max)),damage=ceil(S*side(1,max)),
           parent=floor(S*min(h0+d0,1-p1)))
    v['drift']=robust(v,((p0,p1),(h0+d0,h1+d1)),rate)
    return v
def trial(ids=SELECT):
    delta=(10,12,14,16,18,20,25,30,40,50)
    for active,before in raw(ids):
        z=layers(active,before)
        data={k:[]for k in delta}
        for i,box in enumerate(boxes()):
            C=batch(z,box)
            for k in delta:
                a=bound(C,box,F(-k,1000),F(40,1000),192)
                data[k].append((a['drift']['net_lower'],a['drift']['conditional_upper'],a['net'][0]))
            print(len(active),i,data[10][-1],data[18][-1],flush=True)
        print('summary',len(active),[(k,min(r[0]for r in v),max(r[1]for r in v),min(r[2]for r in v))for k,v in data.items()],flush=True)
if __name__=='__main__':trial()
