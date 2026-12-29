import struct
from hashlib import sha256
def need(t):
    if not t:raise ValueError("integrity")
# Canonical feature-major order. Each block carries a width byte.
def canonical(model,layout):
    words=struct.unpack('<771h',model)
    return list(words) if layout else [words[257*c+i] for i in range(257) for c in range(3)]
def restore(words,layout):
    need(len(words)==771 and layout in (0,1))
    packed=words if layout else words[0::3]+words[1::3]+words[2::3]
    return struct.pack('<771h',*packed)
def decode(base,patch,block):
    need(1<=block<=771 and len(base)==771)
    p=0
    out=[]
    for i in range(0,len(base),block):
        need(p<len(patch))
        k=patch[p]; p+=1
        n=min(len(base)-i,block)
        size=(n*k+7)//8
        need(k<=16 and p+size<=len(patch))
        bits=int.from_bytes(patch[p:p+size],'little')
        p+=size
        need(bits.bit_length()<=n*k)
        zs=[(bits>>(k*j))&((1<<k)-1)for j in range(n)]
        need(max(zs).bit_length()==k)
        for j,z in enumerate(zs):
            t=-1-(z//2) if z%2 else z//2
            out.append((base[i+j]+t+32768)%65536-32768)
    need(p==len(patch))
    return out
def rebuild(manifest,base,patch):
    need(len(manifest)==106)
    code,a,b,block,size=struct.unpack('<4sBBHH',manifest[:10])
    need(code==b'ID16' and a in (0,1) and b in (0,1) and len(patch)==size)
    need(sha256(base).digest()==manifest[10:42] and sha256(patch).digest()==manifest[74:])
    w=decode(canonical(base,a),patch,block)
    v=restore(w,b)
    need(sha256(v).digest()==manifest[42:74])
    return v
