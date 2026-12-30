"""Commit verified theta transitions in a private bank with a frozen Q34 anchor."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from struct import pack,unpack
import json,base64,ctypes as ct,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from theta151_build import ELF
Q=1<<24
BANK='c25d243c34bf4352346d91d3763214aa75b7fb26bfe646ab4b99572a7a244590'
REF='0d41676b2e4089eedefa409e72b84b12bf405ebd97a527399b4f96ee9ff9d57d'
def h(b):return sha256(b).hexdigest()
def need(x):
    if not x:raise ValueError('spectral update')
def read(file,stamp):
    b=(ROOT/file).read_bytes()
    need(h(b)==stamp)
    return json.loads(b)
def vector(x):return pack('<151Q',*x)
def packet(x,y):
    return b''.join(pack('<QQ',a,Q+b-a)for a,b in zip(x,y,strict=True))
class Native:
    def __init__(self,elf):
        b=elf.read_bytes()
        if elf.suffix=='.b64':b=base64.b64decode(b,validate=True)
        need(h(b)==ELF)
        with TemporaryDirectory()as d:
            p=Path(d)/'theta151.so'
            p.write_bytes(b)
            self.lib=ct.CDLL(str(p))
        self.fn=self.lib.theta151
        self.fn.argtypes=[ct.c_void_p,ct.c_size_t]*3
        self.fn.restype=ct.c_uint64
        p=read('history_theta_bridge.json',BANK)
        self.anchor=vector(p['features_q34'])
        self.stages=tuple(map(vector,p['weights']))
    def call(self,b,s,f):
        need(type(b)is bytes and type(s)is bytearray and type(f)is bytes)
        c=(ct.c_ubyte*len(s)).from_buffer(s)
        return self.fn(b,len(b),f,len(f),ct.addressof(c),len(s))
    def apply(self,old,new):
        # The user of this interface supplies original and adjacent stage indices.
        need(type(old)is int and type(new)is int and 0<=old<=6 and 0<=new<=6 and abs(old-new)==1)
        cur=bytearray(self.stages[old])
        msg=packet(unpack('<151Q',cur),unpack('<151Q',self.stages[new]))
        need(self.call(msg,cur,self.anchor)==0 and cur==self.stages[new])
        return bytes(cur)
def run(elf):
    bank=read('history_theta_bridge.json',BANK)
    rows=bank['weights']
    refs=read('history_theta_bridge_check.json',REF)['steps']
    op=Native(elf)
    live=bytearray(vector(rows[0]))
    chain=[]
    rejected=0
    def deny(b,s,f):
        nonlocal rejected
        before=bytes(s)
        need(op.call(b,s,f)==1 and before==s)
        rejected+=1
    for i,j in [(j-1,j) for j in range(1,7)]+[(j+1,j)for j in range(5,-1,-1)]:
        b=packet(rows[i],rows[j])
        if i<j:need(h(b)==refs[j]['repair_packet_sha256'])
        need(live==op.stages[i])
        deny(b[:-1],live,op.anchor)
        deny(b,live,op.anchor[:-1])
        deny(b,live,bytes(len(op.anchor)))
        deny(b,live,b'\xff'*len(op.anchor))
        deny(b,live[:-8],op.anchor)
        # Change each of the two words at each location, including the final pair.
        for k in range(302):
            for bit in (0,8,24,42,63):
                invalid=bytearray(b)
                invalid[8*k+bit//8]^=1<<(bit%8)
                deny(bytes(invalid),live,op.anchor)
        # Preserve total mass but move two ticks across a prefix boundary.
        t=rows[i].copy()
        src=next(z for z,x in enumerate(t)if x>2)
        t[src]-=2
        t[(src+1)%151]+=2
        deny(packet(rows[i],t),live,op.anchor)
        need(op.call(b,live,op.anchor)==0 and live==op.apply(i,j))
        need(h(live)==refs[j]['u64_sha256'])
        deny(b,live,op.anchor)
        value=sum(x*y for x,y in zip(unpack('<151Q',live),bank['features_q34'],strict=True))
        need(value==refs[j]['q34_dot'])
        chain.append([i,j,h(b),h(live),value])
    need(live==op.stages[0])
    return dict(program=h(Path(__file__).read_bytes()),elf=ELF,chain=chain,
              unchanged_rejections=rejected,restored=True,anchor=h(op.anchor))
if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),indent=1,sort_keys=True))
