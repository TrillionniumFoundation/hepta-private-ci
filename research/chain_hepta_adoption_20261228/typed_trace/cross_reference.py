"""Exact offline reference for the positive HTE3/HTE4 cross-reader fixture. No Rust or data access."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,math,re
P=Path(__file__).resolve().parent
UNIT=1<<48
H=1<<27
S=1<<102
BASE=(1<<74)+(1<<45)
UPPER=BASE+(1<<27)
RATES=[UPPER,UPPER,BASE,BASE,0,1<<47,1<<102,(1<<128)-1]
def require(x,msg):
    if not x:raise ValueError(msg)
def coeff(r,b):
    if r>64*S:return 0
    shift=8 if b==62 else next(j for j in range(9) if r<=(S<<j)//4)
    steps=14 if b==62 else 20
    q=1<<b
    s=round(F(q*r,S<<shift))
    a=q
    for k in range(steps,0,-1):a=q-round(F(a*s,q*k))
    for _ in range(shift):a=round(F(a*a,q))
    return a
def state(r,i,b):
    drive=H if i%2==0 else -H
    q=1<<b
    a=coeff(r,b)
    second=drive*UNIT+round(F(-drive*UNIT*a,q))
    return [0,second,round(F(second*a,q))]
def ideal(r,i):
    """Enclose the exact, unrounded continuous solution at both positive time steps."""
    x=F(r,S)
    if x>200:
        lo,hi=1-F(1,1<<200),F(1)
    else:
        require(0<=x<=1,"series interval")
        lo=sum(((-1)**(k+1)*x**k/math.factorial(k) for k in range(1,81)),F(0))
        hi=lo+x**81/math.factorial(81)
    require(0<=lo<=hi<=1,"probability enclosure")
    rows=[(F(0),F(0)),(lo,hi),(lo*(1-hi),hi*(1-lo))]
    result=[]
    for left,right in rows:
        a,b=left*H*UNIT,right*H*UNIT
        require(round(a)==round(b) and round(a/UNIT)==round(b/UNIT),"isolated exact roundings")
        sign=-1 if i%2 else 1
        result.append((sign*round(a),sign*round(a/UNIT)))
    return result
def check():
    src=(P/"temporal_trace_cross.rs").read_bytes()
    cfg=json.loads((P/"cross_plan.json").read_bytes())
    require(hashlib.sha256(src).hexdigest()==cfg["extra"]["temporal_trace_cross"],"test source")
    fixed={key:[int(k.strip()) for k in row.split(",") if k.strip()] for key,row in re.findall(
        r"const (\w+): \[i(?:64|128); 8\] = \[([0-9,\s-]+)\];",src.decode())}
    require(len(fixed)==9 and all(len(v)==8 for v in fixed.values()),"Rust numeric constants")
    data={}
    for b,hid,out in [(62,["ZERO","OLD_SECOND","OLD_THIRD"],["ZERO_OUT","OLD_OUT","THIRD_OUT"]),
                      (102,["ZERO","NEW_SECOND","NEW_THIRD"],["ZERO_OUT","NEW_OUT","THIRD_OUT"])]:
        values=[state(r,i,b) for i,r in enumerate(RATES)]
        for frame in range(3):
            x=[q[frame] for q in values]
            require(x==fixed[hid[frame]],"hidden oracle")
            require([round(F(n,UNIT)) for n in x]==fixed[out[frame]],"display oracle")
        data[b]=[[(x,round(F(x,UNIT))) for x in row] for row in values]
    ref=[ideal(r,i) for i,r in enumerate(RATES)]
    counts=[]
    widths=[8,151,196]
    require(max(widths)==(8192-317)//40 and all(317+40*w<=8192 for w in widths),"encoded width")
    require("for width in [8, 151, 196] {" in src.decode(),"frozen widths")
    for w in widths:
        frame_stats=[]
        for frame in range(3):
            pairs=lambda a,b,j:sum(a[i%8][frame][j]!=b[i%8][frame][j] for i in range(w))
            def delta(a,b):
                return dict(hidden=pairs(a,b,0),visible=pairs(a,b,1))
            frame_stats.append(dict(step=frame+1,between=delta(data[62],data[102]),
                                    q62_vs_ideal=delta(data[62],ref),q102_vs_ideal=delta(data[102],ref)))
        counts.append(dict(width=w,record_bytes=317+40*w,frames=frame_stats))
    edge=[]
    for i in (2,0):
        read=lambda a:dict(hidden_delta_half=a[i][1][0]-(1<<47),visible=a[i][1][1])
        edge.append(dict(rate_q102=RATES[i],q62=read(data[62]),q102=read(data[102]),ideal=read(ref)))
    return dict(boundary=edge,runs=counts,distinct_files=18,file_payload_bytes=6*sum(v["record_bytes"] for v in counts),
                old_frames=9,old_state_coordinates=3*sum(x["width"]for x in counts),
                visible_changed=sum(x["frames"][1]["between"]["visible"] for x in counts),
                third_hidden_changed=sum(x["frames"][2]["between"]["hidden"] for x in counts))
if __name__=="__main__":print(json.dumps(check(),sort_keys=True,indent=2))
