"""Exact integer IEEE binary64 oracle; no float/libm or candidate import."""
EXP = 0x7ff0000000000000
FRAC = 0x000fffffffffffff
SIGN = 0x8000000000000000
NAN = 0x7ff8000000000000
COUNTS = {"oracle_calls":0,"binary_operations":0,"roundings":0,
          "integer_bit_peak":0}
OP_CAP = 2048
BIT_CAP = 8192

def track(*values):
    peak=max((abs(x).bit_length() for x in values),default=0)
    COUNTS["integer_bit_peak"]=max(COUNTS["integer_bit_peak"],peak)
    if peak>BIT_CAP:
        raise ArithmeticError("exact oracle bit cap")

def finite(w):
    return w & EXP != EXP

def decode(w):
    if type(w) is not int or not 0<=w<1<<64:
        raise ValueError("u64 word required")
    s=w>>63
    exponent=(w>>52)&2047
    m=w&FRAC
    if exponent==0:
        return -m if s else m,-1074
    m|=1<<52
    return -m if s else m,exponent-1075

def rounded(n,e,zero_sign=0):
    COUNTS["roundings"]+=1
    track(n,e)
    if not n:
        return zero_sign<<63
    negative=n<0
    n=abs(n)
    quantum=max(n.bit_length()-1+e-52,-1074)
    shift=quantum-e
    track(quantum,shift)
    if shift>0:
        divisor=1<<shift
        quotient,remainder=divmod(n,divisor)
        half=1<<(shift-1)
        track(divisor,half,quotient,remainder)
        if remainder>half or (remainder==half and quotient&1):
            quotient+=1
    else:
        quotient=n<<(-shift)
    track(quotient)
    sign=SIGN if negative else 0
    if not quotient:
        return sign
    exponent=quotient.bit_length()-1+quantum
    if exponent>1023:
        return sign|EXP
    if exponent<-1022:
        if quantum!=-1074 or quotient>=1<<52:
            raise AssertionError("subnormal normalization")
        return sign|quotient
    length=quotient.bit_length()
    if length>53:
        if quotient!=1<<53:
            raise AssertionError("normal carry")
        quotient>>=1
    elif length<53:
        quotient<<=53-length
    if not 1<<52<=quotient<1<<53:
        raise AssertionError("normal significand")
    return sign|((exponent+1023)<<52)|(quotient-(1<<52))

def binary(op,a,b):
    COUNTS["binary_operations"]+=1
    if COUNTS["binary_operations"]>OP_CAP:
        raise ArithmeticError("exact oracle operation cap")
    if not finite(a) or not finite(b):
        if (not finite(a) and a&FRAC) or (not finite(b) and b&FRAC):
            return NAN
        if op=="add":
            if not finite(a) and not finite(b) and (a^b)&SIGN:
                return NAN
            return a if not finite(a) else b
        if ((a&~SIGN)==0 or (b&~SIGN)==0):
            return NAN
        return ((a^b)&SIGN)|EXP
    na,ea=decode(a)
    nb,eb=decode(b)
    track(na,ea,nb,eb)
    if op=="mul":
        track(na*nb)
        return rounded(na*nb,ea+eb,(a^b)>>63)
    if op!="add":
        raise ValueError("closed oracle operation")
    e=min(ea,eb)
    left=na<<(ea-e)
    right=nb<<(eb-e)
    n=left+right
    track(left,right,n)
    zero_sign=int(n==0 and (a&~SIGN)==0 and (b&~SIGN)==0
                  and (a&SIGN)!=0 and (b&SIGN)!=0)
    return rounded(n,e,zero_sign)

def oracle(kernel,words):
    COUNTS["oracle_calls"]+=1
    if COUNTS["oracle_calls"]>63:
        raise ArithmeticError("exact oracle invocation cap")
    if not all(finite(x) for x in words):
        return 2,None
    if kernel=="residual":
        a,b,x,ell,rhs=words
        ax=binary("mul",a,x)
        bell=binary("mul",b,ell)
        h=binary("add",ax,bell)
        r=binary("add",h,rhs^SIGN)
        intermediate=(ax,bell,h,r)
        output=(h,r)
    elif kernel=="slope":
        a,b,t=words
        bt=binary("mul",b,t)
        s=binary("add",a,bt)
        intermediate=(bt,s)
        output=(s,)
    elif kernel=="scale7":
        seed,*gradient=words
        output=tuple(binary("mul",seed,x) for x in gradient)
        intermediate=output
    else:
        raise ValueError("closed oracle kernel")
    if not all(finite(x) for x in intermediate):
        return 3,None
    if kernel=="slope" and ((output[0]&SIGN)!=0 or output[0]==0):
        return 4,None
    return 0,output
