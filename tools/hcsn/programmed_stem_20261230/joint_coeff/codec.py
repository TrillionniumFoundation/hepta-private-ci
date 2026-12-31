"""745-byte parameter block. No source letters, image archive or label lookup at runtime."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
NBITS=5960
OFFSET=50336
PIN='f201e392678d865cbb4a3fadd215cbf8930bb3206f778c98c7375736a92193a2'


def require(ok):
    if not ok:
        raise ValueError('unsupported optical field')


def encode():
    packet=json.loads((HERE/'PAYLOAD.json').read_bytes())
    buf=bytes.fromhex(packet['hex'])
    require(packet['nbits']==NBITS==len(buf)*8 and sha256(buf).hexdigest()==PIN==packet['sha256'])
    return np.unpackbits(np.frombuffer(buf,'u1'),bitorder='little')


def recover(bits):
    require(type(bits) is np.ndarray and bits.dtype==np.uint8 and bits.shape==(NBITS,))
    require(bits.max()<=1)
    buf=np.packbits(bits,bitorder='little').tobytes()
    require(sha256(buf).hexdigest()==PIN)
    return buf


class Spec:
    """Coordinates only. Fixed syntax of one digit group after another."""
    def __init__(self,buf):
        require(len(buf)==NBITS//8 and buf[:4]==b'JC01')
        (self.height,self.width,self.scale,self.rows,self.cols,self.n,self.high,self.low,
         self.steps,self.pixels,self.min_h,self.min_w)=buf[4:16]
        cfg=[v/1000. for v in struct.unpack('<37h',buf[16:90])]
        self.half,self.pad,self.edge,self.accept,self.margin=cfg[:5]
        self.spread=cfg[5:7]
        self.shear=cfg[7:10]
        self.aspect=cfg[10:20]
        self.topology=cfg[20:]
        self.lines=[]
        cursor=90
        for digit in range(10):
            size=buf[cursor]
            cursor+=1
            for _ in range(size):
                n=buf[cursor]
                steps=buf[cursor+1:cursor+1+n]
                cursor+=n+1
                segments=[[]]
                for t in steps:
                    if t==100:
                        segments.append([])
                    else:
                        require(t<100)
                        segments[-1].append(divmod(t,10))
                require(all(len(s)>1 for s in segments))
                self.lines.append((digit,segments))
        require(len(self.lines)==33 and cursor==len(buf)-270)
        self.bias=np.asarray([int.from_bytes(buf[p:p+3],'little',signed=True)
                              for p in range(cursor,len(buf),3)],'<i4').reshape(9,10)


def open_reader(bits):
    cfg=Spec(recover(bits))
    from importlib.util import spec_from_file_location,module_from_spec
    mod=spec_from_file_location('joint_coeff_interpreter',HERE/'optics.py')
    runtime=module_from_spec(mod)
    mod.loader.exec_module(runtime)
    return runtime.Reader(cfg)


def open_layer(layer):
    require(type(layer) is np.ndarray and layer.shape==(2560,28))
    return open_reader(layer.reshape(-1)[OFFSET:OFFSET+NBITS])
