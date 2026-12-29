"""Per-coordinate closed form verification from the prior 151 pinned rates, independent of HRQ1."""
from hashlib import sha256
from pathlib import Path
from struct import pack
import json,re
P=Path(__file__).resolve().parent
def require(ok,msg):
    if not ok:raise ValueError(msg)
def sha(b):return sha256(b).hexdigest()
Q=1<<24
U=1<<48
S=1<<102
def nearest(n,d):
    q,r=divmod(abs(n),d)
    return (-1 if n<0 else 1)*(q+int(2*r>d or (2*r==d and q%2)))
def solve(y,d,r,t):
    p=r*t
    if p>64*S:return d*U
    m=0
    while 4*p>S<<m:m+=1
    z=nearest(p,1<<m)
    a=S
    for n in range(20,0,-1):a=S-nearest(a*z,n*S)
    for _ in range(m):a=nearest(a*a,S)
    return d*U+nearest((y-d*U)*a,S)
def single(j,t,r):
    if j<40 or j>=155 or t==10:
        d=Q//2 if j==1 else Q if j<28 and j!=4 else 0
        return (d*U,10,d,d*U)
    drive=(-Q if j%2 else Q)
    if j%5==0 and t==65:
        prev=solve(0,drive,r,29)
        return (prev,39,-drive,solve(prev,-drive,r,26))
    return (0,10,drive,solve(0,drive,r,t-10))
def main():
    src=(P/"temporal_trace_anchored.rs").read_bytes()
    require(sha(src)=="5fad5731611366823a1406c27543a63f71237747d7d30aee506ad24f26aeae5b","P385")
    part=re.search(r"const RATES: \[u128; 151\] = \[([^]]+)\];",src.decode())
    rates=[int(k) for k in part.group(1).split(",") if k.strip()]+[0]*105
    require(len(rates)==256 and sha(b"".join(r.to_bytes(16,"big") for r in rates))=="a468ce5cc26e46946b5e2b0d6b128280ae53c1a35112f781b0db8f275ee4001c","original table")
    raw=(P/"cold_plan.json").read_bytes()
    require(sha(raw)=="3b2c0481a6011653920a600b688e0a63b454da9edcd612b7626acc31881364ba","plan")
    plan=json.loads(raw)
    ticks=[]
    frames=[]
    for t in [10,20,39,65]:
        data=[single(j,t,r) for j,r in enumerate(rates)]
        state=[v[-1] for v in data]
        shown=[nearest(x,U) for x in state]
        per_row=[a.to_bytes(10,"big",signed=True)+pack(">Qii",when,d,d) for a,when,d,_ in data]
        typed=dict(rows=sha(b"".join(per_row)),hidden=sha(b"".join(x.to_bytes(16,"big",signed=True) for x in state)),visible=sha(pack(">256q",*shown)))
        ref=plan["ticks"][len(frames)]
        require(ref["micros"]==t and all(v==ref[k] for k,v in typed.items()),"closed-form frame")
        frames.append((per_row,state,shown))
        ticks.append(dict(t=t,positive=sum(x>0 for x in shown),visible=sum(x!=0 for x in shown),
                          hidden_only=sum(x!=0 and y==0 for x,y in zip(state,shown))))
    spans=[]
    for i in range(1,len(frames)):
        (pa,px,py),(a,x,y)=frames[i-1:i+1]
        count=lambda q,w:sum(v!=z for v,z in zip(q,w))
        spans.append(dict(start=ticks[i-1]["t"],end=ticks[i]["t"],changed_rows=count(pa,a),
              changed_hidden=count(px,x),changed_display=count(py,y),
              changed_hidden_only=sum(v!=w and b==c for v,w,b,c in zip(px,x,py,y))))
    require(spans[1]["changed_rows"]==0 and spans[1]["changed_hidden_only"]>0,"same rows, changing trace")
    return dict(signed_states=4*256,ticks=ticks,intervals=spans)
if __name__=="__main__":print(json.dumps(main(),sort_keys=True,indent=2))
