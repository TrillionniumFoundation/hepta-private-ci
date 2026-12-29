"""Integer-only checks of saved IEEE words; no generator or gradient calls."""
import struct
from reader_io import require


def fixed(word,bits):
    fracbits,expbits=(52,11) if bits==64 else (23,8)
    exponent=(word>>fracbits)&((1<<expbits)-1); frac=word&((1<<fracbits)-1)
    require(exponent!=(1<<expbits)-1,'Finite complete saved binary word')
    value=frac if exponent==0 else ((1<<fracbits)|frac)<<(exponent-1)
    return -value if word>>(bits-1) else value


def nearest(n,shift):
    if shift<=0: return n<<(-shift)
    q,r=divmod(n,1<<shift); half=1<<(shift-1)
    return q+int(r>half or (r==half and q&1))


def rounded(n,power,bits):
    """RNE of exact n*2**power to a finite binary32/64 integer word."""
    require(type(n) is int and abs(n).bit_length()<=4096,'Bounded exact rounding integer')
    if n==0: return 0
    sign=int(n<0); magnitude=abs(n)
    fracbits,bias,expmax=(52,1023,2047) if bits==64 else (23,127,255)
    subpower=1-bias-fracbits
    step=max(subpower,magnitude.bit_length()-1+power-fracbits)
    mantissa=nearest(magnitude,step-power)
    if not mantissa: return sign<<(bits-1)
    if mantissa>=(1<<(fracbits+1)): mantissa>>=1; step+=1
    if mantissa<(1<<fracbits):
        require(step==subpower,'Subnormal quantum'); exponent=0; fraction=mantissa
    else:
        exponent=step+fracbits+bias; fraction=mantissa-(1<<fracbits)
        require(1<=exponent<expmax,'Finite round-to-nearest endpoint')
    return (sign<<(bits-1))|(exponent<<fracbits)|fraction


def promote32(raw):
    require(type(raw) is bytes and len(raw)%4==0,'Complete binary32 bytes')
    out=bytearray(2*len(raw))
    for i,(word,) in enumerate(struct.iter_unpack('<I',raw)):
        v=fixed(word,32)
        converted=rounded(v,-149,64) if v else (word>>31)<<63
        struct.pack_into('<Q',out,8*i,converted)
    return bytes(out)


def narrow64(raw):
    require(type(raw) is bytes and len(raw)%8==0,'Complete binary64 bytes')
    out=bytearray(len(raw)//2)
    for i,(word,) in enumerate(struct.iter_unpack('<Q',raw)):
        v=fixed(word,64)
        converted=rounded(v,-1074,32) if v else (word>>63)<<31
        struct.pack_into('<I',out,4*i,converted)
    return bytes(out)


def proposed_word(old,proxy):
    # Producer first does binary64 old + (1/16)*(proxy/2**20), then binary32.
    # Exact zero from addition is +0 under round-to-nearest; the proxy zero
    # is an integer-derived +0, so no -0+-0 case occurs here.
    total=(fixed(old,32)<<925)+(proxy<<1050)
    intermediate=rounded(total,-1074,64)
    v=fixed(intermediate,64)
    return rounded(v,-1074,32) if v else (intermediate>>63)<<31


def proxy_exponent(greatest):
    exponent=(greatest>>52)&2047; fraction=greatest&((1<<52)-1)
    if exponent: return exponent-1023+int(bool(fraction))
    if not fraction: return 0
    return fraction.bit_length()-1-1074+int(bool(fraction&(fraction-1)))


def proxy_word(word,exponent):
    n=fixed(word,64)
    return (-1 if n<0 else 1)*nearest(abs(n),1074-20+exponent)
