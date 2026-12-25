"""Independent strict reader for complete global-eta evidence, no environment."""
from fractions import Fraction as F
from math import gcd
import struct


def fraction(raw,offset):
    assert offset+9<=len(raw)
    sign,n,d=struct.unpack_from('>BII',raw,offset);offset+=9
    assert sign in (0,1) and 1<=n<=8192 and 1<=d<=8192 and offset+n+d<=len(raw)
    numerator=raw[offset:offset+n];denominator=raw[offset+n:offset+n+d];offset+=n+d
    assert n==1 or numerator[0]!=0
    assert denominator[0]!=0
    a,b=int.from_bytes(numerator,'big'),int.from_bytes(denominator,'big')
    assert b>0 and gcd(a,b)==1 and not (a==0 and sign)
    return F(-a if sign else a,b),offset


def slots(raw):
    assert len(raw)>=20
    magic,first,count,width=struct.unpack_from('<8sIII',raw)
    assert magic==b'HPTGEV1\0' and width in (1,2)
    position=20;answer=[]
    for _ in range(count):
        row=[]
        for _ in range(width):
            value,position=fraction(raw,position);row.append(value)
        answer.append(tuple(row))
    assert position==len(raw)
    return first,answer


def pmf(raw):
    assert len(raw)>=16
    magic,count,size=struct.unpack_from('<8sII',raw)
    assert magic==b'HPTGPM1\0' and 1<=count<=54 and 1<=size<=8192 and 16+size<=len(raw)
    encoded=raw[16:16+size];assert encoded[0]!=0
    denominator=int.from_bytes(encoded,'big');position=16+size
    answer={};prior=None;all_gcd=denominator
    for _ in range(count):
        reward,position=fraction(raw,position)
        assert max(abs(reward.numerator).bit_length(),reward.denominator.bit_length())<=128
        assert position+5<=len(raw)
        calls,length=struct.unpack_from('<BI',raw,position);position+=5
        assert 1<=calls<=7 and 1<=length<=8192 and position+length<=len(raw)
        encoded=raw[position:position+length];position+=length
        assert encoded[0]!=0
        numerator=int.from_bytes(encoded,'big');assert 0<numerator<=denominator
        all_gcd=gcd(all_gcd,numerator)
        key=(reward,calls);assert prior is None or key>prior
        prior=key;answer[key]=F(numerator,denominator)
    assert position==len(raw) and sum(answer.values(),F(0))==1 and all_gcd==1
    return answer
