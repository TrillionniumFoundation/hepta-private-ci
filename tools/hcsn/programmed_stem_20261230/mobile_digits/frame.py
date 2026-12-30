"""Emit the fixed HMDG0001 frame on stdout. No answers travel with the inputs."""
import base64
from hashlib import sha256
from pathlib import Path
import struct
import sys
import zlib

HERE = Path(__file__).resolve().parent
DATA = HERE.parent/'knowledge_distill'
MAGIC = b'HMDG0001'
KEYS = '9ed739d908da806c021146b0e6eff25644555d5ca663f5b27ef481e04b884ab5'
TEST = 'aa1449ca4c175d848ae963223b3f4d83dfd3f5a8549c902dbf7f301d7a63872d'
SIZE = 80 + (120+60)*384*4


def require(ok):
    if not ok:
        raise ValueError('unexpected mobile digit data')


def body(stem, expected, rows):
    text = (DATA/(stem+'.i32.z.base64')).read_bytes()
    require(0 < len(text) <= 300000)
    raw = base64.b64decode(b''.join(text.split()), validate=True)
    d = zlib.decompressobj()
    result = d.decompress(raw, rows*384*4+1)
    require(len(result) == rows*384*4 and d.eof and not d.unused_data and not d.unconsumed_tail)
    require(sha256(result).hexdigest() == expected)
    return result


def frame():
    w, x = body('KEYS', KEYS, 120), body('TEST', TEST, 60)
    header = struct.pack('<8sII32s32s', MAGIC, len(w), len(x), bytes.fromhex(KEYS), bytes.fromhex(TEST))
    data = header+w+x
    require(len(data) == SIZE)
    return data


if __name__=='__main__':
    require(len(sys.argv)==1)
    sys.stdout.buffer.write(frame())
