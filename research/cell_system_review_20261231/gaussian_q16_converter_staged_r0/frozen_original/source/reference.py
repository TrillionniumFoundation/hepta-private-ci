"""Independent exact-Fraction specification; no floating point arithmetic."""
from fractions import Fraction
import struct

Q,K=1<<24,1<<16
ONE_BITS,HALF_BITS=0x3ff0000000000000,0x3fe0000000000000
IN_MAGIC=int.from_bytes(b'HGPQ16I0','little')
OUT_MAGIC=int.from_bytes(b'HGPQ16O0','little')
BAD,UNIT=0xffffffff,0xfffffffe

def probability(bits):
    if type(bits) is not int or not 0<=bits<=ONE_BITS:
        raise ValueError('noncanonical nonnegative binary64 probability')
    exponent,fraction=bits>>52,bits&((1<<52)-1)
    if exponent==0:return Fraction(fraction,1<<1074)
    significand=(1<<52)+fraction
    power=exponent-1075
    return Fraction(significand<<max(power,0),1<<max(-power,0))

def nearest_even(value):
    """Round a signed rational directly; independent of the positive shift kernel."""
    negative=value<0
    x=-value if negative else value
    q,r=divmod(x.numerator,x.denominator)
    if 2*r>x.denominator or (2*r==x.denominator and q%2):q+=1
    return -q if negative else q

def expected(src,out,work):
    """Core contract for disjoint loans already admitted by the original ABI."""
    if not (type(src) is bytes and type(out) is bytes and type(work) is bytes):
        raise TypeError('exact bytes required')
    if (len(src),len(out),len(work))!=(80,128,64):return BAD,src,out,work
    magic,version,qscale,kscale,word,depth,prefix,bits,res0,res1=struct.unpack('<10Q',src)
    if (magic,version,qscale,kscale,res0,res1)!=(IN_MAGIC,1,Q,K,0,0):return BAD,src,out,work
    if not Q//4<=word<=3*Q//4 or depth>4 or prefix>=1<<depth or bits>ONE_BITS:
        return BAD,src,out,work
    p=probability(bits)
    action=nearest_even(K*(2*p-1))
    if abs(action)>=K:return UNIT,src,out,work
    exponent=bits>>52
    shift=1058-exponent
    mantissa=(1<<52)+(bits&((1<<52)-1))
    scaled=2*K*p
    quotient=scaled.numerator//scaled.denominator
    residual=(scaled-quotient)*(1<<shift)
    assert residual.denominator==1
    remainder=residual.numerator
    rounded=action+K
    increment=rounded-quotient
    assert 35<=shift<=53 and increment in (0,1)
    sign=1 if action>0 else 2 if action<0 else 0
    exact_sign=1 if p>Fraction(1,2) else 2 if p<Fraction(1,2) else 0
    output=struct.pack('<16Q',OUT_MAGIC,1,Q,K,word,depth,prefix,bits,sign,abs(action),
        mantissa,shift,quotient,remainder,increment,0)
    scratch=struct.pack('<8Q',exponent,rounded,1<<(shift-1),exact_sign,0,0,0,0)
    return 128,src,output,scratch

def canonical_input(bits,word=Q//2,depth=0,prefix=0):
    return struct.pack('<10Q',IN_MAGIC,1,Q,K,word,depth,prefix,bits,0,0)

def half_grid_bits(k):
    """Exactly encode (2k+1)/2^18 using integer normalization, no float cast."""
    if type(k) is not int or not 0<=k<2*K:raise ValueError('half-grid index')
    n=2*k+1;highest=n.bit_length()-1;exponent=highest-18
    significand=n<<(52-highest)
    return ((exponent+1023)<<52)|(significand-(1<<52))
