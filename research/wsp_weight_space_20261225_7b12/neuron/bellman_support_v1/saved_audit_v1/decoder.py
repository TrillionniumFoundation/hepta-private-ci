from fractions import Fraction as F
from math import gcd
import hashlib,struct
COST=F(1,100)

def require(c,m):
    if not c:raise ValueError(m)


def digest(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}


def take_f(raw,pos):
    require(pos+9<=len(raw),'F_HEADER')
    sign,n,d=struct.unpack_from('>BII',raw,pos);pos+=9
    require(sign in (0,1) and 1<=n<=8192 and 1<=d<=8192 and pos+n+d<=len(raw),'F_LENGTH')
    aa,bb=raw[pos:pos+n],raw[pos+n:pos+n+d]
    require((n==1 or aa[0]!=0) and bb[0]!=0,'F_MINIMAL')
    a,b=int.from_bytes(aa,'big'),int.from_bytes(bb,'big')
    require(gcd(a,b)==1 and not(a==0 and sign),'F_CANONICAL')
    return F(-a if sign else a,b),pos+n+d


def enc_f(x):
    a=abs(x.numerator).to_bytes(max(1,(abs(x.numerator).bit_length()+7)//8),'big')
    b=x.denominator.to_bytes((x.denominator.bit_length()+7)//8,'big')
    return struct.pack('>BII',int(x<0),len(a),len(b))+a+b


def rec(x):
    a=x*(1<<32);lo=a.numerator//a.denominator;hi=-((-a.numerator)//a.denominator)
    return {'fraction_sha256':hashlib.sha256(enc_f(x)).hexdigest(),
            'numerator_bits':abs(x.numerator).bit_length(),'denominator_bits':x.denominator.bit_length(),
            'Q32_interval':[lo,hi],'display_not_used_for_decisions':float(x)}


def atoms(raw,pos,n,den):
    out={};previous=None
    for _ in range(n):
        reward,pos=take_f(raw,pos)
        require(pos+5<=len(raw),'ATOM_HEADER')
        calls,size=struct.unpack_from('<BI',raw,pos);pos+=5
        require(1<=calls<=7 and 1<=size<=8192 and pos+size<=len(raw),'ATOM_SIZE')
        bb=raw[pos:pos+size];pos+=size
        require(bb[0]!=0,'ATOM_MINIMAL')
        num=int.from_bytes(bb,'big');key=(reward,calls)
        require(0<num<=den and (previous is None or previous<key),'ATOM_ORDER')
        out[key]=F(num,den);previous=key
    require(pos==len(raw),'ATOM_TRAILING')
    return out


def old_pmf(raw):
    magic,n,ds=struct.unpack_from('<8sII',raw)
    require(magic in (b'HPTSPM1\0',b'HPTGPM1\0') and 1<=n<=1932 and 1<=ds<=8192,'OLD_PMF')
    den=int.from_bytes(raw[16:16+ds],'big');require(den>0,'DEN')
    out=atoms(raw,16+ds,n,den);require(sum(out.values(),F())==1,'PMF_MASS')
    return out


def stats(pmf):
    mean=sum((r*p for (r,n),p in pmf.items()),F())
    calls=sum((n*p for (r,n),p in pmf.items()),F())
    hinge=sum((max(-r-1,F())*p for (r,n),p in pmf.items()),F())
    rem=F(1,20);tail=F()
    for (r,n),p in sorted(pmf.items()):
        x=min(rem,p);tail-=r*x;rem-=x
        if rem==0:break
    require(rem==0,'TAIL')
    risk=20*tail;net=mean-COST*calls
    return dict(mean=mean,calls=calls,hinge=hinge,risk=risk,net=net,J=net-risk/4,F_eta1=net-5*hinge-F(1,4))


def decimals(v):
    if isinstance(v,F):return rec(v)
    if isinstance(v,dict):return {str(k):decimals(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [decimals(x) for x in v]
    return v
