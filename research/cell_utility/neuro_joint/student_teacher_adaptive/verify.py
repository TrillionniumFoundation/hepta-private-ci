"""Check the price inequalities, frozen cuts and optimal adversarial risk without C++ or an LP."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys
import zlib

from ..student_teacher_recheck import verify as r

v,S,G,K,check=r.v,r.S,r.G,r.K,r.check
HERE=Path(__file__).parent
R,W=2*K,2*K+1
NOW,NO=-R-1,R+1
M,N,CAP=16,64,550
PRICE=10**8
LIM=G//20


def convolution(a,b):
    # Fixed digits 240 bits wide. Each coefficient <= (sum a)*(sum b) <= S**2.
    check(min(a)>=0 and min(b)>=0 and sum(a)<=S and sum(b)<=S)
    packed=lambda row:int.from_bytes(b"".join(x.to_bytes(30,"big") for x in row),"big")
    buf=(packed(a)*packed(b)).to_bytes(30*(len(a)+len(b)-1),"big")
    return [int.from_bytes(buf[i:i+30],"big")//S for i in range(0,len(buf),30)]


def check_cut(table,rows,support,name,record):
    m=len(record["weights"])
    raw=zlib.decompress(bytes.fromhex(record["packed"]))
    check(sha256(raw).hexdigest()==name and len(raw)==4*W*m)
    check(1<=m<=M)
    active=[0]*W
    active[K]=S
    hit=[0]*(m+1)
    for t in range(m+1):
        mass=[[0]*W for _ in range(2)]
        moved=[0]*(W+2*R)
        for i,x in enumerate(active):
            mode=table[t*W+i]
            if mode==2:
                hit[t]+=x
            if mode==1 and t<m:
                offset,row=struct.unpack_from("<HH",raw,4*(t*W+i))
                check(row<2 and offset-R in support)
                mass[row][i]=x
                moved[i+offset]+=x
        if t==m:
            break
        batch=[convolution(x,y) for x,y in zip(rows,mass,strict=True)]
        updated=[(u+w)*99//100+z//100 for u,w,z in zip(*batch,moved,strict=True)]
        active=updated[R:R+W]
        hit[t+1]=sum(updated[R+W:])
    check(sum(hit)<=S and hit[0]==0)
    bounds=[max(0,int((Q(x,S)-m*v.E)*G)) for x in hit[1:]]
    check(bounds==record["weights"])
    return bounds


def conditional(table,cols,possible,loss,rates,q):
    n=len(rates)
    prior=[int(x==2)*rates[-1][0] for x in table[n*W:(n+1)*W]]
    delay=0
    for j in range(n-1,-1,-1):
        top=rates[j][0]
        nxt=[]
        for i,mode in enumerate(table[j*W:(j+1)*W]):
            if mode==0:
                nxt.append(0)
            elif mode==2:
                # At time zero, only the central (ASK) state is reachable.
                check(j>0 or i!=K)
                nxt.append(rates[j-1][0] if j else 0)
            else:
                check(mode==1 and 0<i<R)
                best=max(v.value(side[i],prior,top) for side in cols)
                # Direct scan of available support, including both saturated tails.
                peak=max([top]+[prior[k] for k in range(W) if k-i in possible])
                delay+=int(peak>top)
                check(peak>=best)
                nxt.append((best*(v.D-q)+peak*q)//v.D)
        prior=nxt
    width=max(high-low for low,high in rates)
    err=v.E*n
    low=max(0,Q(prior[K],G)-err)
    high=min(1,Q(prior[K]+width+2*n,G)+err+Q(n*loss,S))
    return r.span((low,high)),delay


def first_hits(policy,row):
    survivors=[0]*W
    survivors[K]=S
    yes=[0]*(M+1)
    no=[0]*(M+1)
    for j in range(M+1):
        for i,mode in enumerate(policy[j*W:(j+1)*W]):
            if mode==0:
                no[j]+=survivors[i]
            if mode==2:
                yes[j]+=survivors[i]
            if mode!=1:
                survivors[i]=0
        if j<M:
            # Group the tails before rounding, as in the nominal reference.
            unscaled=[]
            for seq in (survivors,row):
                unscaled.append(int.from_bytes(b"".join(x.to_bytes(30,"big") for x in seq),"big"))
            buf=(unscaled[0]*unscaled[1]).to_bytes(30*(len(row)+W-1),"big")
            values=[int.from_bytes(buf[i:i+30],"big") for i in range(0,len(buf),30)]
            yes[j+1]=sum(values[R+W:])//S
            no[j+1]=sum(values[:R])//S
            survivors=[u//S for u in values[R:R+W]]
    lost=S-sum(yes)-sum(no)
    check(0<=lost<=M*(6*K+4))
    pilot=[]
    arrival=[]
    for j in range(1,M+1):
        paid=sum(min(i,j)*(x+y) for i,(x,y) in enumerate(zip(yes,no,strict=True)))
        pilot.append(r.span((max(0,Q(paid,S)-j*M*v.E),min(j,Q(paid+lost*j,S)+j*M*v.E))))
        arrival.append(r.span((max(0,Q(yes[j],S)-M*v.E),min(1,Q(yes[j]+lost,S)+M*v.E))))
    return arrival,pilot


def lifetime(row):
    # Scalar reverse recursion for the fixed 550 barrier. Use integer convolution
    # for interior states and the exact reset tail for each drawdown.
    vals=[S]*CAP
    kernel=row[R-CAP+1:R+CAP]
    reset=[sum(row[R+i+1:]) for i in range(CAP)]
    unit=S-sum(row)+1
    lo=hi=Q(0)
    lengths=[[0,0]]
    for j in range(N-1):
        lo+=max(Q(0),Q(vals[0],S)-j*v.E)
        hi+=min(Q(1),Q(vals[0]+j*unit,S)+j*v.E)
        lengths.append(r.span((lo,hi)))
        # Values are individually bounded by S. The kernel sums to at most S.
        digits=lambda x:int.from_bytes(b"".join(i.to_bytes(30,"little") for i in x),"little")
        full=(digits(kernel)*digits(vals)).to_bytes(30*(len(kernel)+len(vals)-1),"little")
        nested=[int.from_bytes(full[j:j+30],"little") for j in range(0,len(full),30)]
        vals=[(nested[CAP-1+k]+vals[0]*reset[k])//S for k in range(CAP)]
    return lengths


def menus(table,rows,passed):
    costs=[]
    measures=[]
    for i,row in enumerate(rows):
        hit,fees=first_hits(table,row)
        life=lifetime(row)
        costs.append(fees)
        measures.append([[r.combined(hit[t-1],life[N-t-u]) for u in (0,1)]+[hit[t-1]]
                         for t in range(1,M+1)])
    schedules=[]
    for t in range(M):
        menu={}
        for h,p in passed.items():
            if h==NO:
                menu[h]=(0,0,0)
                continue
            verify=int(h!=NOW)
            if verify and t+1==M:
                continue
            h_gain,o_gain,i_sent=[r.combined(measures[i][t][verify],p[i]) for i in range(3)]
            if verify:
                i_sent=[x+y for x,y in zip(i_sent,measures[2][t][2],strict=True)]
            menu[h]=(h_gain[0]-i_sent[1],h_gain[1]-i_sent[0],o_gain[0])
        schedules.append(menu)
    return schedules,costs[2]


def audit_upper(schedule,fees,checks,certificates,worst):
    bounds=[]
    for m in range(1,M+1):
        cert=certificates[str(m)]["certificate"]
        weights=cert["weights"]
        check(all(type(w) is int and w>=0 and len(checks[k])>=m for k,w in weights.items()))
        numerator=(sum(weights.values())*LIM-PRICE*fees[m-1][0])*G
        for j in range(m):
            charge=sum(checks[k][j]*w for k,w in weights.items())
            numerator+=max(pair[1]*PRICE*G-charge*worst[key][0] for key,pair in schedule[j].items())
        bound=-((-numerator)//(PRICE*G))
        check(bound==cert["upper"])
        bounds.append(bound)
    return bounds


def repeated(table,moves,probability,rule):
    # Each period draws exactly one whole T and keeps it on every panel, preserving
    # all one-panel marginals but breaking the conditional distribution requirement.
    opened=0
    for j in moves:
        x=0
        for t,choice in enumerate(rule,1):
            x+=j
            mode=2 if x>K else 0 if x< -K else table[t*W+K+x]
            if mode==2 and j>=choice:
                opened+=probability[j+R]
            if mode!=1:
                break
    value=Q(opened,v.DEN)
    return r.span((max(0,value-v.E),min(1,value+v.E)))


def run(raw,packet):
    selection=json.loads((HERE/"selection.json").read_bytes())
    check(all(sha256((HERE/key).read_bytes()).hexdigest()==h for key,h in selection["files"].items()))
    check(selection["price_scale"]==PRICE and selection["grid"]==G)
    control=json.loads((HERE/"../student_teacher_duo/selection.json").read_bytes())
    check(sha256(packet).hexdigest()==control["packet"]["digest"])
    moves=list(struct.unpack_from("<"+"h"*v.KEYS,packet))
    possible=set(moves)
    check(max(possible)==R and min(possible)>=-R)
    policy=packet[2*v.KEYS:]
    check(len(policy)==(M+1)*W and policy[K]==1)
    totals=r.masses(raw,moves)
    rows=[[x*S//v.DEN for x in row] for row in totals]
    check(v.read_laws(raw,moves)==rows[2:])
    cuts={k:check_cut(policy,rows[2:],possible,k,u) for k,u in selection["cuts"].items()}
    print("checked",len(cuts),"cuts",file=sys.stderr,flush=True)
    passing={h:r.gate(totals,h) for h in possible}
    passing[NOW]=[[G,G]]*4
    passing[NO]=[[0,0]]*4
    rates={h:r.adverse(p,r.MAIN) if h!=NO else [0,0] for h,p in passing.items()}
    schedule,fees=menus(policy,rows,passing)
    bounds=audit_upper(schedule,fees,cuts,selection["details"],rates)
    check(max(bounds)==selection["upper"])
    chosen=selection["selected"]
    rule=chosen["rule"]
    m=len(rule)
    utility=[sum(schedule[j][h][i] for j,h in enumerate(rule))-fees[m-1][1-i] for i in range(2)]
    one=sum(schedule[j][h][2] for j,h in enumerate(rule))
    check(utility==chosen["resource"] and max(bounds)-utility[0]==selection["gap"]>=0)
    check(one==chosen["laws"]["one"]["active"][0]>=60*G)
    print("utility",utility,"upper",max(bounds),file=sys.stderr,flush=True)
    cols=[v.columns(row,W,False) for row in rows[2:]]
    loss=S-min(map(sum,rows[2:]))
    risk,delay=conditional(policy,cols,possible,loss,[rates[h] for h in rule],r.MAIN)
    check(risk==chosen["adversary"]["interval"] and risk[1]<=LIM)
    check(delay==chosen["adversary"]["delayed"])
    duration=json.loads((r.HERE/"audit.json").read_bytes())["durations"][str(r.MAIN)]
    check(duration==selection["sensitivity"][str(r.MAIN)]["duration"] and duration[1]<=8*G)
    correlated={name:repeated(policy,possible,row,rule)
                for name,row in zip(("independent","sizes"),totals[2:],strict=True)}
    return dict(upper=bounds,utility=utility,one=one,cuts=len(cuts),risk=risk,delay=delay,duration=duration,
                repeated=correlated,grid=G,selection=sha256((HERE/"selection.json").read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:3])),sort_keys=True,indent=2))
