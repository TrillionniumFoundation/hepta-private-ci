"""In-memory directory exchange. No records are saved."""
from datetime import date
from fractions import Fraction as F
from struct import pack,unpack
from ..direct_repeated.study import check


def integer(x):
    check(x>=0,"unsigned")
    n = max(1,(x.bit_length()+7)//8)
    return pack(">H",n)+x.to_bytes(n,"big")


def encode(p):
    check(len(p)==3 and min(p)>=0 and sum(p)==1,"forecast")
    return b"".join(integer(x.numerator)+integer(x.denominator) for x in p[:2])


class Reader:
    def __init__(self,data):
        self.data = data

    def take(self,n):
        check(n<=len(self.data),"truncated")
        v,self.data = self.data[:n],self.data[n:]
        return v

    def size(self):
        n, = unpack(">H",self.take(2))
        check(n>0,"empty")
        return n

    def integer(self):
        b = self.take(self.size())
        check(len(b)==1 or b[0]!=0,"noncanonical")
        return int.from_bytes(b,"big")

    def forecast(self):
        out = []
        for _ in range(2):
            n,d = self.integer(),self.integer()
            check(d>0 and n<=d,"range")
            v = F(n,d)
            check((v.numerator,v.denominator)==(n,d),"fraction")
            out.append(v)
        check(sum(out)<=1,"simplex")
        return out[0],out[1],1-sum(out)


def upload(index,case,p):
    label = pack(">I",index)
    body = bytearray(label+pack(">BH",case.base,len(case.keys)))
    for f,d in case.keys:
        field = f.encode("utf-8")
        body += pack(">H",len(field))+field+pack(">I",date.fromisoformat(d).toordinal())
    body += encode(p)
    reader = Reader(body)
    receipt = bytes(reader.take(4))
    bit, = unpack(">B",reader.take(1))
    keys = []
    for _ in range(reader.size()):
        name = reader.take(reader.size()).decode("utf-8")
        day, = unpack(">I",reader.take(4))
        keys.append((name,date.fromordinal(day).isoformat()))
    check(receipt==label and bit==case.base and tuple(keys)==case.keys,"record")
    check(reader.forecast()==p and not reader.data,"uplink")
    return len(body)+len(receipt)


def download(index,p,q):
    label = pack(">I",index)
    body = label+pack(">B",p!=q)+(encode(q) if p!=q else b"")
    reader = Reader(body)
    receipt = reader.take(4)
    flag, = unpack(">B",reader.take(1))
    restored = reader.forecast() if flag else p
    check(receipt==label and restored==q and not reader.data,"downlink")
    return len(body)+len(receipt)
