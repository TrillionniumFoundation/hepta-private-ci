"""Per-piece reversible transport for a pinned pair of little-endian FP32 states."""
import struct,zlib,hashlib
def require(ok):
    if not ok:raise ValueError('codec consistency')
def plane(b):
    require(len(b)%4==0)
    return b''.join(b[i::4] for i in range(4))
def undo(b):
    n=len(b)//4
    require(n*4==len(b))
    out=bytearray(len(b))
    for i in range(4):out[i::4]=b[i*n:(i+1)*n]
    return bytes(out)
def combine(a,b,k,reverse=False):
    require(len(a)==len(b) and len(a)%4==0 and k in (3,4))
    if k==3:
        return (int.from_bytes(a,'little')^int.from_bytes(b,'little')).to_bytes(len(a),'little')
    fmt='<%dI'%(len(a)//4)
    return struct.pack(fmt,*[(x+y if reverse else y-x)&0xffffffff for x,y in zip(struct.unpack(fmt,a),struct.unpack(fmt,b))])
def variants(a,b):
    require(0<len(b)<=4096 and len(a)==len(b))
    return [b,zlib.compress(b,6),zlib.compress(plane(b),6)]+[zlib.compress(plane(combine(a,b,k)),6)for k in (3,4)]
def decode(a,k,data):
    require(k in range(5))
    b=zlib.decompress(data)if k else data
    if k>=2:b=undo(b)
    if k>=3:b=combine(a,b,k,True)
    require(len(b)==len(a))
    return b
def digest(b):return hashlib.sha256(b).digest()
def describe(a,b,rows):
    require(len(a)==len(b)==100352 and len(rows)==25)
    return b'D497'+digest(a)+digest(b)+b''.join(struct.pack('>BH32s',k,len(buf),digest(buf))for k,buf in rows)
def parse(side,a,b_id):
    require(len(side)==943 and side[:4]==b'D497' and side[4:36]==digest(a) and side[36:68].hex()==b_id)
    rows=list(struct.iter_unpack('>BH32s',side[68:]))
    require(len(rows)==25 and all(0<=k<=4 and 0<n<=4096 for k,n,h in rows))
    return rows
