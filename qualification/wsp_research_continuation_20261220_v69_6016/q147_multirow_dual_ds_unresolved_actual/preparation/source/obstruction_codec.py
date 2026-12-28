"""SOURCE_ONLY. Integer decoding of saved scalar encodings; no float operation."""
from fractions import Fraction as F
import struct
MAX_BITS=8192
SIGN=1<<63
ABS=SIGN-1
def need(v,msg):
    if not v:raise ValueError(msg)
def add(c,k,n=1):c[k]=c.get(k,0)+n
def checked(x):
    need(type(x) is F and max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=MAX_BITS,
         "bounded exact scalar")
    return x
def f64_word(w,count,field):
    need(type(w) is int and 0<=w<(1<<64),"raw F64 word")
    e=(w>>52)&2047;m=w&((1<<52)-1)
    need(e!=2047,"finite saved F64")
    if e:m|=1<<52;power=e-1075
    else:power=-1074
    if w&SIGN:m=-m
    x=F(m<<power) if power>=0 else F(m,1<<(-power))
    add(count,field)
    return checked(x)
def original_record(raw,count):
    need(len(raw)>=9,"complete original rational header")
    sign,ns,ds=struct.unpack_from("<BII",raw)
    need(sign in (0,1) and ds>0 and ns<=1024 and ds<=1024 and len(raw)==9+ns+ds,
         "bounded original rational record")
    nr=raw[9:9+ns];dr=raw[9+ns:]
    need((not nr or nr[-1]!=0) and dr[-1]!=0 and (nr or sign==0),"minimal original integer words")
    n=int.from_bytes(nr,"little");d=int.from_bytes(dr,"little")
    if sign:n=-n
    x=F(n,d)
    need(x.numerator==n and x.denominator==d,"original reduced rational")
    add(count,"original_active_RHS_Fraction_decodes")
    return checked(x)
def index_original_records(raw,count):
    need(raw[:8]==b"HQ147FR1" and len(raw)>=12,"original codec magic")
    total=struct.unpack_from("<I",raw,8)[0];need(total==38483,"whole original count")
    offsets=[];pos=12
    for i in range(total):
        need(pos+9<=len(raw),"complete scalar length header")
        sign,ns,ds=struct.unpack_from("<BII",raw,pos)
        need(sign in (0,1) and ds>0 and pos+9+ns+ds<=len(raw),"bounded complete record extent")
        end=pos+9+ns+ds
        if i<13165:offsets.append((pos,end))
        pos=end;add(count,"original_rational_length_headers")
    need(pos==len(raw) and len(offsets)==13165,"full EOF; active prefix only")
    return offsets
def dyadic(pair,count):
    need(type(pair) is list and len(pair)==2 and type(pair[0]) is str
         and len(pair[0])<=2050 and type(pair[1]) is int and 0<=pair[1]<MAX_BITS,"saved dyadic encoding")
    n=int(pair[0],16);d=1<<pair[1]
    need(format(n,"x")==pair[0],"canonical signed hexadecimal numerator")
    x=F(n,d)
    need(x.numerator==n and x.denominator==d,"saved reduced dyadic")
    add(count,"new_original_RHS_Fraction_decodes")
    return checked(x)
def reserve(row,count):
    nraw=row["RN32_reserve_numerator_hex"];draw=row["RN32_reserve_denominator_hex"]
    need(type(nraw) is str and type(draw) is str and len(nraw)<=2050 and len(draw)<=2050,"bounded reserve integer text")
    n=int(nraw,16);d=int(draw,16)
    need(n>=0 and d>0 and d&(d-1)==0 and hex(n)==nraw and hex(d)==draw,"saved nonnegative dyadic reserve")
    x=F(n,d);need(x.numerator==n and x.denominator==d,"saved reduced reserve")
    add(count,"saved_reserve_Fraction_decodes")
    return checked(x)
