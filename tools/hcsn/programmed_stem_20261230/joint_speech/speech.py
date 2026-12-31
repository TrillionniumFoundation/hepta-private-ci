"""Read one full parameter block, including lettering and status routing. No old weights."""
from pathlib import Path
from hashlib import sha256
import json
import struct
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_signal'))
import organ

NBITS=7488
PIN='56c698673195ec683d5634c2b1dc16b2af5c97577a1edeb1adb6276f922d3f9e'


def require(ok):
    if not ok:
        raise ValueError('invalid speech parameter block')


def encode():
    p=json.loads((HERE/'PAYLOAD.json').read_bytes())
    raw=bytes.fromhex(p['hex'])
    require(len(raw)*8==NBITS==p['nbits'] and sha256(raw).hexdigest()==p['sha256']==PIN)
    return np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')


def checked(bits):
    require(type(bits) is np.ndarray and bits.shape==(NBITS,) and bits.dtype==np.uint8)
    require(bits.max()<=1)
    raw=np.packbits(bits,bitorder='little').tobytes()
    require(sha256(raw).hexdigest()==PIN)
    return raw


class Head(organ.Head):
    def __init__(self,raw):
        super().__init__(raw[:-8])
        marker,self.floor,self.clip,self.seed=struct.unpack('<4sBBH',raw[-8:])
        require(marker==b'AFE1' and self.floor*self.clip<=80)

    def emit(self,wire,*,stateful=True):
        rendered=super().emit(wire,stateful=stateful)
        if self.floor:
            rng=np.random.default_rng(self.seed)
            noise=self.floor*rng.normal(size=len(rendered.pcm)).clip(-self.clip,self.clip)
            rendered.pcm=np.rint(rendered.pcm+noise).clip(-32768,32767).astype('<i2')
        return rendered


def open_signal(bits):
    return Head(checked(bits))


def open_page(layer,offset):
    require(type(offset) is int and offset>=0 and type(layer) is np.ndarray and
            layer.shape==(2560,28) and offset+NBITS<=layer.size)
    return open_signal(layer.reshape(-1)[offset:offset+NBITS])
