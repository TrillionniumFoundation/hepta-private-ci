"""Pure Python reconstruction of all 43,008 forecasts. No network or workflow data."""
from fractions import Fraction as F
from pathlib import Path
import json
import struct
from hashlib import sha256
import math
import check_design

HERE=Path(__file__).resolve().parent
Q=2**24
GRID_PIN="f55e0fe7505aabf7dcdcb256cf510c112aae263388c1fb415eb855272d9f085f"
BODY_PIN="fc7d0d3abafa5e54e9b636055ce643840739e74f3e0ee607631314710fd93b4e"
DESIGN_PIN="a9eedecd386533642539a349b93cbf1fb5c0fac6d49bc9add0b462ca632bbf36"

def check(x, what):
    if not x:
        raise ValueError(what)


def hash_bytes(data):
    return sha256(data).digest()


def display(data):
    return hash_bytes(data).hex()


def word(x):
    check(0 <= x <= 1, "probability domain")
    return math.floor(x*Q+0.5)


def f32(x):
    return struct.unpack(">f",struct.pack(">f",x))[0]


def alarm(p, cost):
    # A dyadic p has an exact comparison to the rational boundary.
    a,b=p.as_integer_ratio()
    return 2*a < b if cost == 1 else 6*a <= 5*b


def forecast(seq):
    # Count adjacent successes by the previous observation. Separately update
    # each of four posterior states and normalize marginal evidence.
    seen=[[0,0],[0,0]]
    modes=[(550,2,450,10),(300,20,800,100),(100,150,850,500),(50,650,998,990)]
    w=[v[0]/1000 for v in modes]
    init=lambda v: F(3,8)+F(v,16000)
    states=[word(init(v[-1])) for v in modes]
    pulls=[word(init(v[-1])/4) for v in modes]
    result=[[],[]]
    for i,s in enumerate(seq):
        if i:
            seen[seq[i-1]][s]+=1
        n0,n1=seen[s]
        result[1].append((2*n1+1)/(2*(n0+n1+1)))
        hazard=[]
        for j,(_,low,hi,_) in enumerate(modes):
            low/=1000
            hi/=1000
            x=(states[j]-3*Q//8)*16/Q
            check(0<=x<=1,"four-mode state")
            hit=x*(1-hi if s else hi)
            likelihood=hit+(1-x)*(1-low if s else low)
            w[j]*=likelihood
            obs=word(3/8+(hit/likelihood)/16)
            states[j]=pulls[j]+(obs*3+2)//4
            x=(states[j]-3*Q//8)*16/Q
            hazard.append(low+(hi-low)*x)
        total=((w[0]+w[1])+w[2])+w[3]
        w=[v/total for v in w]
        p=0.
        for weight,risk in zip(w,hazard):
            p+=weight*risk
        result[0].append(1-p)
    return result



def verify_file(name,pin,root=HERE):
    content=(root/name).read_bytes()
    check(display(content)==pin,name)
    return content


def outputs(root=HERE):
    # Return exact forecasts as nested dictionaries and lists of dyadic Python floats.
    check_design.check(root)
    verify_file("DESIGN.sha256",DESIGN_PIN,root)
    grid=json.loads(verify_file("GRID.json",GRID_PIN,root))
    check(grid["design"]==DESIGN_PIN and grid["body"]==BODY_PIN,"protocol")
    bank=[]
    for record in grid["parts"]:
        check(record["first"]==len(bank),"first column")
        rows=verify_file(record["path"],record["sha256"],root).decode().splitlines()
        check(len(rows)==record["count"],"piece length")
        bank.extend(bytes.fromhex(r) for r in rows)
    check(len(bank)==len(set(bank))==grid["column_count"],"bank length")
    check(display(b"".join(bank))==grid["bank_sha256"],"bank commitment")
    variants={}
    for cell in grid["cells"]:
        size,cost,key=cell["size"],cell["cost"],cell["encoding"]
        cols={}
        for name,location in cell["columns"].items():
            raw=bank[location]
            v=struct.unpack("<256f",raw) if key=="fp32" else [x/Q for x in struct.unpack("<256I",raw)]
            check(all(0<=x<=1 for x in v),"score domain")
            cols[name]=v
        variants[size,cost,key]=cols
    check(len(variants)==12 and all(len(row)==14 for row in variants.values()),"grid shape")
    return variants


def references(seq):
    sides=forecast(seq)
    m=0.0
    for bit in seq:
        m=0.75*m+(2*bit-1)/4
    return dict(four=sides[0][-1],jeffreys=sides[1][-1],sma4=sum(seq[4:])/4,
                laplace=(1+sum(seq))/10,ewma=.5+.45*m,constant90=.9)


def old_guard(p,cost,key):
    t=cost/(1+cost)
    m=(t+.9)/2
    if key=="q24":
        # The guard's continuous breakpoints are rational. Quantize its final value once.
        x=F(p)
        edge=F(cost,cost+1)
        middle=(edge+F(9,10))/2
        raw=x+max(F(0),x-edge)/4-max(F(0),x-middle)/2
        return ((2*raw.numerator*Q+raw.denominator)//(2*raw.denominator))/Q
    y=f32(p+f32(.25*max(0,f32(p-f32(t)))))
    return f32(y+f32(-.5*max(0,f32(p-f32(m)))))


def project(parent,truth,cost,key):
    if alarm(parent,cost)==alarm(truth,cost):
        return truth
    if key=="q24":
        last=(cost*Q-int(cost==1))//(cost+1)
        return (last+int(not alarm(parent,cost)))/Q
    f=lambda w:struct.unpack(">f",struct.pack(">I",w))[0]
    j=struct.unpack(">I",struct.pack(">f",cost/(cost+1)))[0]
    top=j-int(not alarm(f(j),cost))
    return f(top+int(not alarm(parent,cost)))


def check_all():
    scores=outputs()
    model=json.loads(verify_file("BODY.json",BODY_PIN))["models"]
    bits=[list(map(int,f"{i:08b}")) for i in range(256)]
    side=[references(seq) for seq in bits]
    words=safety=0
    for (size,cost,key),data in scores.items():
        base=bytes.fromhex(model[size]["raw_pred_f32le"])
        check(display(base)==model[size]["raw_pred_sha256"],"physical commitment")
        enc=f32 if key=="fp32" else (lambda v:word(v)/Q)
        for i,v in enumerate(struct.unpack("<256f",base)):
            check(0<=v<=1,"physical range")
            compare={k:enc(p) for k,p in side[i].items()}
            p=compare["parent"]=enc(v)
            compare["guard"]=old_guard(p,cost,key)
            for k in ("four","jeffreys"):
                raw=enc((p+compare[k])/2)
                compare["raw_"+k+"_half"]=raw
                protected=compare[k+"_half"]=project(p,raw,cost,key)
                compare[k+"_full"]=project(p,compare[k],cost,key)
                check(alarm(protected,cost)==alarm(p,cost)==alarm(v,cost),"alarm safety")
                safety+=1
            check(set(compare)==set(data),"all columns")
            for name,want in compare.items():
                check(data[name][i]==want,(size,cost,key,name,i,data[name][i],want))
                words+=1
    print("verified",words,"exact scores",safety,"decision checks")
    check(words==43008 and safety==6144,"denominator")


if __name__=="__main__":
    check_all()
