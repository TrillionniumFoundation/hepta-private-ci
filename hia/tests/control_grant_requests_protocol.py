"""Whole-object case transport and fixed raw ABI framing; no result decisions."""
from dataclasses import dataclass
import struct

MASK=(1<<64)-1
MAXIMUM=1048576
INVALID=(1<<32)-1
SHORT=INVALID-1
SOURCE=303104
BODY=303168
REPLY=331328
WORK=8
CANDIDATES=1024
CANDIDATE_STRIDE=2360
REQUEST_STRIDE=440

def put(data,at,value):
    assert 0<=value<=MASK
    struct.pack_into("<Q",data,at,value)

def word(data,at):
    return struct.unpack_from("<Q",data,at)[0]

def records(values):
    values=list(values)
    return struct.pack("<Q",len(values))+b"".join(struct.pack("<Q",len(v))+v for v in values)

def split_records(raw):
    assert len(raw)>=8
    count=word(raw,0);at=8;values=[]
    assert count<=(len(raw)-8)//8
    for _ in range(count):
        assert at+8<=len(raw)
        size=word(raw,at);at+=8
        assert size<=len(raw)-at
        values.append(raw[at:at+size]);at+=size
    assert at==len(raw)
    return values

@dataclass(frozen=True)
class Case:
    label:str
    words:tuple
    scope:str
    def record(self):
        assert len(self.words)==13 and self.words[0]==1
        assert all(isinstance(v,int) and 0<=v<=MASK for v in self.words)
        return struct.pack("<13Q",*self.words)
