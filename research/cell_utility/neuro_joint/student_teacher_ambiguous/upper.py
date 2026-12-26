"""Rebuild all nominal upper constraints and a legal adverse path. No LP or C++ dependency."""
from fractions import Fraction as Q
from hashlib import sha256
from itertools import accumulate
import json
from pathlib import Path
import struct
import sys

from . import verify as audit

a=audit.a
HERE,G,S,D,K,R,W,check=audit.HERE,a.G,a.S,a.D,a.K,a.R,a.W,a.check
P=10**8
BUDGET=G//20
N=2*R+1


def witness(policy,normal,columns,q,published):
    # All immediate gates. Find a legal kernel at each decision, then propagate the
    # probability of each decision time using only this stored, observable policy.
    n=16
    prior=[int(mode==2)*G for mode in policy[n*W:]]
    packed=bytearray()
    path={}
    for j in range(n-1,-1,-1):
        result=[]
        choices=[]
        for k,mode in enumerate(policy[j*W:(j+1)*W]):
            side=0
            if mode==1:
                values=[a.v.v.value(row[k],prior,G) for row in columns]
                side=int(values[1]>values[0])
                result.append((max(values)*(D-q)+q*G)//D)
            else:
                result.append(G if mode==2 and j else 0)
            choices.append(side)
        path[j]=choices
        prior=result
    check(prior[K]==published["floor"])
    first=[0]*(n+1)
    mass=[0]*W
    mass[K]=S
    for j in range(n+1):
        sources=[[0]*W for _ in normal]
        forced=[0]*(W+2*R)
        for k,x in enumerate(mass):
            mode=policy[j*W+k]
            if mode==2:
                first[j]+=x
            if j==n:
                continue
            packed.extend(struct.pack("<HH",2*R,path[j][k]))
            if mode==1:
                sources[path[j][k]][k]=x
                forced[k+2*R]=x
        if j==n:
            break
        projected=[a.v.convolution(row,source) for row,source in zip(normal,sources,strict=True)]
        next_=[(x+y)*(D-q)//D+z*q//D for x,y,z in zip(*projected,forced,strict=True)]
        mass=next_[R:R+W]
        first[j+1]=sum(next_[R+W:])
    check(first[0]==0 and sum(first)<=S and sha256(packed).hexdigest()==published["digest"])
    frequencies=[max(0,int((Q(x,S)-n*a.E)*G)) for x in first[1:]]
    check(frequencies==published["weights"])
    return frequencies


def convolution(a,b):
    # First entry is the highest digit, in contrast to the proposal implementation.
    integer=lambda v:int.from_bytes(b"".join(z.to_bytes(30,"big") for z in v),"big")
    n=30*(len(a)+len(b)-1)
    values=(integer(a)*integer(b)).to_bytes(n,"big")
    return [int.from_bytes(values[j:j+30],"big")//S for j in range(0,n,30)]


def all_gates(whole,rows,possible,q):
    """Return necessary risk, H lower/upper flow and I flow. Mode is the menu tier."""
    pad=-((-G*(2*a.E+Q(2*max(S-sum(z) for z in rows)+4,S)))//1)
    low=lambda p:max(0,p*G//S-pad)
    high=lambda p:min(G,-((-p*G)//S)+pad)
    yield 0,0,(0,0,0),(0,0,0)
    yield 1,G,(G,0,0),(G,0,0)
    for move in sorted(possible):
        gates=a.r.gate(whole,move)
        yield 2,a.r.adverse(gates,q)[0],(gates[0][1],0,0),(gates[2][0],0,0)
    tails=a.read(rows)
    columns=[[tail[a.index(k)] for k in range(-3*R,3*R+1)] for tail in tails]
    adversary=[(max(x,y)*(D-q)+q*S*int(k<=R))//D
               for k,x,y in zip(range(-3*R,3*R+1),*columns[2:],strict=True)]
    def expected(row,col):
        return convolution(row,col)[2*R:6*R+1]
    groups=[(rows[0],columns[0]),(rows[2],columns[2]),(rows[2],adversary),(rows[3],adversary)]
    average=[expected(p,v) for p,v in groups]
    for i in range(4*R+1):
        worst=(q*adversary[i]+(D-q)*max(average[2][i],average[3][i]))//D
        yield 3,low(worst),(0,G,high(average[0][i])),(0,G,low(average[1][i]))
    shifts=(16,48,96,160,256,384,512)
    for total in range(-512,513,8):
        # Store the cumulative array from high to low, then subtract two endpoints.
        values=[]
        for probability,weights in groups:
            reverse=[probability[i]*weights[total+4*R-i] for i in range(2*R,-1,-1)]
            values.append(list(reversed(list(accumulate(reverse,initial=0)))))
        for left in shifts:
            for right in shifts:
                l,h=total-left+R,total+right+R
                middle=[(z[l]-z[h])//S for z in values]
                worst=max(tails[2][h]+middle[2],tails[3][h]+middle[3])
                test=low((S*q+(D-q)*worst)//D)
                benefit=(high(tails[0][h]),high(tails[0][l]-tails[0][h]),high(middle[0]))
                cost=(low(tails[2][h]),low(tails[2][l]-tails[2][h]),low(middle[1]))
                yield 4,test,benefit,cost


def totals(exposure,role,flow,upper):
    hit,stay=exposure
    early,verify,late=flow
    paying=role>=2
    mul=lambda x,y:(x[upper]*y+upper*(G-1))//G
    active=mul(stay[int(paying)],early)+mul(stay[2],late)
    if upper:
        return active
    return active+mul(hit,verify)+(hit[0] if paying else 0)


def check_prices(policy,rows,totals_,moves,case,q,cols):
    basis=witness(policy,rows[2:],cols,q,case["basis"])
    menus=list(all_gates(totals_,rows,moves,q))
    trials=[]
    for i in (0,2):
        arrival,fees=a.v.first_hits(policy,rows[i])
        lifetime=a.lengths(rows[i],case["cap"])
        trials.append([(hit,[a.r.combined(hit,lifetime[63-t-n]) for n in range(3)])
                       for t,hit in enumerate(arrival)])
    reports={}
    for category,ceiling in (("single",2),("double",3),("adaptive",4)):
        table=case["tiers"][category]
        groups=[]
        for t in range(16):
            values=[]
            for kind,rate,benefit,cost in menus:
                if kind>ceiling or t+1+int(kind>=2)+int(kind>=3)>16:
                    continue
                net=totals(trials[0][t],kind,benefit,True)-totals(trials[1][t],kind,cost,False)
                values.append((basis[t]*rate,net*P*G))
            groups.append(values)
        outputs=[]
        for n,row in enumerate(table["certificates"],1):
            charge=row["price"]
            check(type(charge) is int and charge>=0 and len(groups[n-1])==row["actions"])
            score=(charge*BUDGET-P*fees[n-1][0])*G
            score+=sum(max(y-charge*x for x,y in picks) for picks in groups[:n])
            check(row["upper"]==-((-score)//(P*G)))
            outputs.append(row["upper"])
        check(len(outputs)==16 and max(outputs)==table["barrier"])
        reports[category]=outputs
    return reports


def run(raw,packet):
    selected=json.loads((HERE/"selection.json").read_bytes())
    check(selected["price"]==P and selected["grid"]==G)
    check(all(sha256((HERE/name).read_bytes()).hexdigest()==h for name,h in selected["files"].items()))
    policy,totals_,moves,rows=audit.read(raw,packet)
    cols=[a.v.v.columns(row,W,False) for row in rows[2:]]
    out={}
    for level,case in selected["levels"].items():
        out[level]=check_prices(policy,rows,totals_,moves,case,int(level),cols)
        print(level,{name:max(values) for name,values in out[level].items()},file=sys.stderr,flush=True)
    return dict(grid=G,selection=sha256((HERE/"selection.json").read_bytes()).hexdigest(),certificates=out)


if __name__=="__main__":
    print(json.dumps(run(*(Path(v).read_bytes() for v in sys.argv[1:3])),sort_keys=True,indent=2))
