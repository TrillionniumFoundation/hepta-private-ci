"""Recover a PKS1 packet from finite simulator laws using Python integers only."""
from math import comb, gcd

SCALE=1<<48
TEACHERS=132
ROUNDS=32
UNIT=24576
DEN=TEACHERS*UNIT**ROUNDS
BANDS=((0,8),(8,32),(32,96))
BRANCH=(0,1,2,4)
CODES=(0,1,2,3,6)
SHAPES=tuple((a,b,c,6-a-b-c) for a in range(7) for b in range(7-a) for c in range(7-a-b))
VERSION=bytes([1,2,6,0])
KINDS=(b"PXA1",b"PXT1",b"PXL1")
MAX_FRAME=8+96*(18+60)


def check(condition):
    if not condition:
        raise ArithmeticError("invalid projection")


def expand(data):
    check(2<=len(data)<=2*TEACHERS and len(data)%2==0)
    states=[]
    for i in range(0,len(data),2):
        row,count=data[i:i+2]
        check(row<len(SHAPES) and count>0 and len(states)+count<=TEACHERS)
        check(i==0 or data[i-2]!=row)
        states.extend([SHAPES[row]]*count)
    check(len(states)==TEACHERS)
    return states


def weights(shape,z):
    check(0<=z<96 and len(shape)==4 and min(shape)>=0 and sum(shape)==6)
    small=tuple(n*(4096-(16-r)*z) for r,n in zip(BRANCH,shape,strict=True))
    return small+(UNIT-sum(small),)


def counts(states,z):
    check(len(states)==TEACHERS)
    options=[tuple(((i+k+1)%TEACHERS,int(k==6),mass)
                   for k,mass in zip(CODES,weights(row,z),strict=True) if mass)
             for i,row in enumerate(states)]
    # Propagate the polynomial in the count of exclusive events at each teacher.
    current=[[1] for _ in states]
    for t in range(ROUNDS):
        nxt=[[0]*(t+2) for _ in states]
        for pol,transitions in zip(current,options,strict=True):
            for target,hit,amount in transitions:
                out=nxt[target]
                for j,v in enumerate(pol,hit):
                    out[j]+=v*amount
        current=nxt
    result=[sum(col) for col in zip(*current,strict=True)]
    check(sum(result)==DEN)
    return result


def four(hist):
    check(len(hist)==ROUNDS+1 and min(hist)>=0 and sum(hist)==DEN)
    nonempty=[k for k,n in enumerate(hist) if n]
    raw=[(SCALE-len(nonempty))*n for n in hist]
    fixed=[int(v>0)+v//DEN for v in raw]
    order=sorted(nonempty,key=lambda j:(-(raw[j]%DEN),j))
    remainder=SCALE-sum(fixed)
    check(0<=remainder<len(nonempty))
    for j in order[:remainder]:
        fixed[j]+=1
    check(sum(fixed)==SCALE and all((v>0)==(w>0) for v,w in zip(hist,fixed,strict=True)))
    return (fixed[1],sum(fixed[2:6]),sum(fixed[6:]))


def derive(states):
    flags=[]
    tails=[]
    for z in range(96):
        hist=counts(states,z)
        flags.append(sum(hist[6:]))
        tails.append(four(hist))
    return flags,tails


def binomial(n,p,d):
    check(0<=p<=d)
    return [comb(n,j)*p**j*(d-p)**(n-j) for j in range(n+1)]


def product(a,b):
    terms=[0]*(len(a)+len(b)-1)
    for i,u in enumerate(a):
        for j,v in enumerate(b):
            terms[i+j]+=u*v
    return terms


def mixed(flags,den):
    check(len(flags)==96 and min(flags)>=0 and max(flags)<=den)
    groups=[]
    numerator=0
    for lo,hi in BANDS:
        values=flags[lo:hi]
        groups.append([sum(v) for v in zip(*(binomial(16,p,den) for p in values),strict=True)])
        numerator+=sum(values)*(192//(hi-lo))
    independent=binomial(47,numerator,den*576)
    factor=576**47
    total=3*(den*576)**47
    rows=[]
    for k,(lo,hi) in enumerate(BANDS):
        i,j=(k+1)%3,(k+2)%3
        outside=product(groups[i],groups[j])
        divisors=(BANDS[i][1]-BANDS[i][0])*(BANDS[j][1]-BANDS[j][0])
        check(factor%divisors==0)
        for flag in flags[lo:hi]:
            same=binomial(47,flag,den)
            hidden=product(binomial(15,flag,den),outside)
            row=[s*factor+h*(factor//divisors)+a for s,h,a in zip(same,hidden,independent,strict=True)]
            check(sum(row)==total and min(row)>0)
            rows.append(row)
    return rows


def correction(exact,quantized):
    words=bytearray()
    shifts=bytearray()
    for old,new in zip(zip(*exact,strict=True),zip(*quantized,strict=True),strict=True):
        check(len(old)==len(new)==96 and min(old)>0 and min(new)>0)
        best=0
        for j in range(1,96):
            if old[j]*new[best]>old[best]*new[j]:
                best=j
        for a,b in zip(old,new,strict=True):
            top,bottom=a*new[best],b*old[best]
            divisor=gcd(top,bottom)
            top//=divisor
            bottom//=divisor
            shift=63+bottom.bit_length()-top.bit_length()
            value=(top<<shift)//bottom
            width=value.bit_length()
            check(63<=width<=64 and -3000<=width-shift<=1)
            words+=(value<<(64-width)).to_bytes(8,"little")
            shifts+=(width-shift).to_bytes(2,"little",signed=True)
    check(len(words)==48*96*8)
    return bytes(words+shifts)


def restore(flags,tails):
    check(len(tails)==len(flags)==96 and flags[0]==0 and tails[0]==(0,0,0))
    check(all(0<v<DEN for v in flags[1:]))
    check(all(len(t)==3 and min(t)>0 and sum(t)<SCALE for t in tails[1:]))
    weights=b"".join(v.to_bytes(6,"little") for row in tails for v in row)
    ratios=correction(mixed(flags,DEN),mixed([row[-1] for row in tails],SCALE))
    return b"PKS1"+VERSION+weights+ratios


def open_model(body,preloaded=None):
    check(body[:4] in KINDS and body[4:8]==VERSION)
    kind=body[:4]
    if kind==KINDS[0]:
        check(len(body)==MAX_FRAME and preloaded is None)
        flags=[int.from_bytes(body[i:i+60],"little") for i in range(8,8+60*96,60)]
        tails=[tuple(int.from_bytes(body[i+j:i+j+6],"little") for j in (0,6,12))
               for i in range(8+60*96,len(body),18)]
    else:
        if kind==KINDS[1]:
            check(preloaded is None)
            states=expand(body[8:])
        else:
            check(len(body)==8 and preloaded is not None)
            states=expand(preloaded)
        flags,tails=derive(states)
    return restore(flags,tails)
