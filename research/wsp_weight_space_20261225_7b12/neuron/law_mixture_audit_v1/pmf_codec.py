"""Strict readers for pinned saved joint PMFs and exact result identities."""
from fractions import Fraction as F
from math import gcd
import hashlib
import struct


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fraction_bytes(value):
    assert type(value) is F
    assert max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=65536
    a,b=abs(value.numerator),value.denominator
    a=a.to_bytes(max(1,(a.bit_length()+7)//8),'big')
    b=b.to_bytes((b.bit_length()+7)//8,'big')
    return struct.pack('>BII',int(value<0),len(a),len(b))+a+b


def read_fraction(raw, offset):
    assert offset+9<=len(raw)
    sign,n,d=struct.unpack_from('>BII',raw,offset);offset+=9
    assert sign in (0,1) and 1<=n<=8192 and 1<=d<=8192 and offset+n+d<=len(raw)
    a,b=raw[offset:offset+n],raw[offset+n:offset+n+d];offset+=n+d
    assert n==1 or a[0]!=0
    assert b[0]!=0
    a,b=int.from_bytes(a,'big'),int.from_bytes(b,'big')
    assert gcd(a,b)==1 and not(a==0 and sign)
    return F(-a if sign else a,b),offset


def pmf(raw):
    assert len(raw)>=16
    magic,count,n=struct.unpack_from('<8sII',raw)
    assert magic in (b'HPTGPM1\0',b'HPTSPM1\0') and count==2 and 1<=n<=8192
    assert 16+n<=len(raw) and raw[16]!=0
    den=int.from_bytes(raw[16:16+n],'big');offset=16+n;out={};prior=None;all_gcd=den
    for _ in range(count):
        reward,offset=read_fraction(raw,offset)
        assert -4<=reward<=1
        assert max(abs(reward.numerator).bit_length(),reward.denominator.bit_length())<=128
        assert offset+5<=len(raw)
        calls,n=struct.unpack_from('<BI',raw,offset);offset+=5
        assert 1<=calls<=7 and 1<=n<=8192 and offset+n<=len(raw) and raw[offset]!=0
        numerator=int.from_bytes(raw[offset:offset+n],'big');offset+=n
        assert 0<numerator<=den
        all_gcd=gcd(all_gcd,numerator)
        key=(reward,calls);assert prior is None or prior<key
        prior=key;out[key]=F(numerator,den)
    assert offset==len(raw) and all_gcd==1 and sum(out.values(),F(0))==1
    distribution={}
    calls=F(0)
    for (reward,n),p in out.items():
        distribution[reward]=distribution.get(reward,F(0))+p
        calls+=n*p
    return distribution,calls


def record(value):
    raw=fraction_bytes(value);q=value*(1<<48)
    return {'display':float(value),'Q48':[q.numerator//q.denominator,-((-q.numerator)//q.denominator)],
            'sha256':sha(raw),'numerator_bits':abs(value.numerator).bit_length(),
            'denominator_bits':value.denominator.bit_length()}
