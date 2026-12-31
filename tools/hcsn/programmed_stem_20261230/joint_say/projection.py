"""Read-only physical page reader for speech. No generator tables or receipt dependencies."""
from hashlib import sha256
from pathlib import Path
import struct
import numpy as np

PAGE='95ac8810da8332ecb7cddb683e73d08b7bf8a1a1e4b8e4de828aef1c15df3cd6'
BLOCK='56c698673195ec683d5634c2b1dc16b2af5c97577a1edeb1adb6276f922d3f9e'
OFFSET=25248
LENGTH=7488
RATE=16000


def require(condition):
    if not condition:
        raise ValueError('invalid projection or request')


class Bank:
    def __init__(self,path,offset=OFFSET):
        raw=Path(path).read_bytes()
        require(len(raw)==71680 and sha256(raw).hexdigest()==PAGE)
        require(type(offset) is int and 0<=offset<=len(raw)-LENGTH)
        bits=np.frombuffer(raw,'u1')[offset:offset+LENGTH]
        b=np.packbits(bits,bitorder='little').tobytes()
        require(bits.max()<=1 and sha256(b).hexdigest()==BLOCK)
        require(b[:4]==b'JR01' and b[-8:-4]==b'AFE1')
        p=struct.unpack_from('<38h',b,4)
        require(p[0]==RATE)
        self.tick,self.edge,self.transition,self.seed=p[1:5]
        self.pitch=p[5:8]
        self.width=p[14:18]
        self.level=p[29]
        self.floor,self.clip,self.dither=struct.unpack_from('<BBH',b,len(b)-4)
        self.ph=np.frombuffer(b,'<u2',8*b[80],81).reshape(-1,8).astype('f8')
        self.ph[:,4:6]/=1000
        i=81+len(self.ph)*16
        self.words=[]
        self.steps=[]
        for _ in range(14):
            self.words.append(b[i+1:i+b[i]+1].decode('ascii'))
            i+=1+b[i]
            self.steps.append([(b[j],self.tick*b[j+1]) for j in range(i+1,i+1+2*b[i],2)])
            i+=1+2*b[i]
        self.route=tuple(b[i:i+8:2])

    def indices(self,state,digits=''):
        require(type(state) is str and type(digits) is str)
        if state=='hypothesis':
            require(1<=len(digits)<=4 and digits.isascii() and digits.isdecimal())
            return [self.route[0]]+[int(c) for c in digits]
        require(state in ('unknown','withdrawn') and not digits)
        return [self.route[3 if state=='unknown' else 2]]

    def text(self,ids):
        return ' '.join(self.words[i] for i in ids)
