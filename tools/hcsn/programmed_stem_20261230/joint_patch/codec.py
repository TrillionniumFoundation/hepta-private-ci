"""Lossless 34th bank relocation. Pin both subimages outside the weight field."""
import struct
from hashlib import sha256
import numpy as np

LEGACY='406db34e24043e556cc8a18cf26eac200aec6a1f454c29ff9964ea3345ee5aeb'
SYMBOL='81438ef00a36a91f1c56d6566580e25e741b8b3e1302afc4b02a896f2f096cdf'
ROWS,C=2560,28
SPLIT=1280*C//8
TOTAL=ROWS*C//8
SIZE=1062
HEADER=struct.Struct('<4sHHHH')
def digest(data):return sha256(data).hexdigest()
def require(ok,why):
    if not ok:raise ValueError(why)

def validate(field):
    require(isinstance(field,np.ndarray) and field.dtype==np.uint8 and
            field.shape==(ROWS,C) and field.max()<=1,'invalid page')

def gap(n):
    require(0<n<=ROWS*C,'bad gap')
    out=bytearray()
    while n>127:
        out.append(128|(n&127))
        n>>=7
    out.append(n)
    return out

def pack(old,payload):
    validate(old)
    require(type(payload) is bytes and len(payload)==SIZE and payload[-1]<2,'payload')
    index=np.flatnonzero(old)
    data=bytearray()
    last=-1
    for pos in index.tolist():
        data.extend(gap(pos-last))
        last=pos
    require(HEADER.size+len(data)<=SPLIT,'old field overflow')
    raw=bytearray(TOTAL)
    HEADER.pack_into(raw,0,b'HQ34',1,len(index),len(data),SIZE)
    raw[HEADER.size:HEADER.size+len(data)]=data
    raw[SPLIT:SPLIT+SIZE]=payload
    return np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little').reshape(ROWS,C)

def unpack(field,legacy=LEGACY,symbol=SYMBOL):
    validate(field)
    data=np.packbits(field,bitorder='little').tobytes()
    magic,v,n,length,width=HEADER.unpack_from(data)
    end=HEADER.size+length
    require((magic,v,width)==(b'HQ34',1,SIZE) and end<=SPLIT,'header')
    require(not any(data[end:SPLIT]) and not any(data[SPLIT+SIZE:]),'nonzero reserve')
    flat=np.zeros(ROWS*C,'u1')
    last=-1
    offset=HEADER.size
    for row in range(n):
        value=0
        for i in range(3):
            require(offset<end,'incomplete code')
            a=data[offset];offset+=1
            value|=(a&127)<<(7*i)
            if a<128:
                require(a>0,'overlong or zero gap')
                break
        else:raise ValueError('gap too wide')
        last+=value
        require(last<len(flat),'out of range')
        flat[last]=1
    require(offset==end,'unread codes')
    payload=data[SPLIT:SPLIT+SIZE]
    require(payload[-1]<2,'high tail')
    require(digest(flat)==legacy and digest(payload)==symbol,'wrong field identity')
    return flat.reshape(ROWS,C),payload
