"""Dyadic componentwise lower bounds, residual upper bounds and exact rounding checks."""
from fractions import Fraction as Q

BANDS=((0,8),(8,32),(32,96))
ONE=1<<63


def check(condition):
    if not condition:
        raise ArithmeticError("invalid assumption for four-category projection")


def binomial(n,p,d,scale):
    check(0<=p<=d and d>0 and 0<=n<=47 and scale>0)
    row=[scale]
    miss=d-p
    for _ in range(n):
        row=[(a*miss+b*p)//d for a,b in zip(row+[0],[0]+row,strict=True)]
    return row


def product(left,right,scale):
    out=[0]*(len(left)+len(right)-1)
    for i,a in enumerate(left):
        for j,b in enumerate(right):
            out[i+j]+=a*b
    return [v//scale for v in out]


def average(rows):
    return [sum(items)//len(rows) for items in zip(*rows,strict=True)]


def law(flags,den,h):
    check(len(flags)==96 and den>0 and 0<=min(flags)<=max(flags)<=den and 1<=h<=256)
    scale=1<<h
    bands=[average([binomial(16,p,den,scale) for p in flags[lo:hi]]) for lo,hi in BANDS]
    total=sum(sum(flags[lo:hi])*(192//(hi-lo)) for lo,hi in BANDS)
    independent=binomial(47,total,576*den,scale)
    rows=[]
    for k,(lo,hi) in enumerate(BANDS):
        peers=product(bands[(k+1)%3],bands[(k+2)%3],scale)
        for p in flags[lo:hi]:
            same=binomial(47,p,den,scale)
            grouped=product(binomial(15,p,den,scale),peers,scale)
            rows.append(average([grouped,same,independent]))
    errors=[scale-sum(row) for row in rows]
    check(min(errors)>=0)
    return rows,errors


def column(a,ea,b,eb):
    check(len(a)==len(b)==len(ea)==len(eb)==96)
    if min(b)<=0 or max(a)<=0:
        return None
    lo=[Q(x,y+e) for x,y,e in zip(a,b,eb,strict=True)]
    hi=[Q(x+e,y) for x,y,e in zip(a,b,ea,strict=True)]
    best=max(range(96),key=hi.__getitem__)
    upper=hi[best]
    lower=max(lo)
    other=max(t for i,t in enumerate(hi) if i!=best)
    result=[]
    for i,(low,high) in enumerate(zip(lo,hi,strict=True)):
        if low>=(other if i==best else upper):
            result.append(ONE)
        else:
            left=low*ONE//upper
            right=min(ONE,high*ONE//lower)
            check(0<=left<=right<=ONE)
            result.append(left if left==right else None)
    return result


def bounded(flags,den,tails,h):
    exact,first=law(flags,den,h)
    rounded,second=law([v[-1] for v in tails],1<<48,h)
    flat=[]
    singular=0
    for a,b in zip(zip(*exact,strict=True),zip(*rounded,strict=True),strict=True):
        outcome=column(a,first,b,second)
        if outcome is None:
            singular+=len(a)
            outcome=[None]*len(a)
        flat.extend(outcome)
    check(len(flat)==4608)
    report=dict(singular=singular,certified=4608-flat.count(None),
                unsettled=flat.count(None)-singular,scale=1<<h,
                error_exact=max(first),error_rounded=max(second))
    return flat,report


def direct(a,b):
    values=[]
    for first,second in zip(zip(*a,strict=True),zip(*b,strict=True),strict=True):
        check(min(first)>0 and min(second)>0)
        best=0
        for j in range(1,len(first)):
            if first[j]*second[best]>first[best]*second[j]:
                best=j
        values.extend((u*second[best]<<63)//(v*first[best]) for u,v in zip(first,second,strict=True))
    check(len(values)==4608)
    return values


def encode(tails,values):
    check(len(tails)==96 and len(values)==4608 and min(values)>=ONE//2 and max(values)==ONE)
    weights=b"".join(v.to_bytes(6,"little") for row in tails for v in row)
    header=b"PKS1"+bytes((1,2,6,0))
    mantissas=b"".join((v<<(64-v.bit_length())).to_bytes(8,"little") for v in values)
    shifts=b"".join((v.bit_length()-63).to_bytes(2,"little",signed=True) for v in values)
    check(len(weights)==1728)
    return header+weights+mantissas+shifts


def decode(flags,tails,formula,reference,method="bounded",levels=(192,256)):
    # reference is the trusted, pre-published PKS1 digest for this version only.
    from hashlib import sha256
    check(len(tails)==len(flags)==96 and flags[0]==0 and tails[0]==(0,0,0))
    check(all(0<v<formula["DEN"] for v in flags[1:]))
    check(all(len(t)==3 and min(t)>0 and sum(t)<1<<48 for t in tails[1:]))
    check(method in ("bounded","direct"))
    history=[]
    if method=="bounded":
        for h in levels:
            values,report=bounded(flags,formula["DEN"],tails,h)
            history.append(report)
            if report["certified"]==4608:
                packet=encode(tails,values)
                if sha256(packet).hexdigest()==reference:
                    return packet,history,"bounded"
    else:
        laws=formula["mixed"]
        values=direct(laws(flags,formula["DEN"]),laws([t[2] for t in tails],1<<48))
        packet=encode(tails,values)
        if sha256(packet).hexdigest()==reference:
            return packet,history,"direct"
    packet=formula["restore"](flags,tails)
    check(sha256(packet).hexdigest()==reference)
    return packet,history,"fallback"
