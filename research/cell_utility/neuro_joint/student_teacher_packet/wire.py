"""Small standalone pipe receiver. The committed digest identifies each permitted packet."""
from hashlib import sha256
from struct import Struct
import sys
import zlib

HEAD=Struct("<4sBBBB")
PARAM,ARRAY=b"PKS1",b"PKM1"
CUTS=(1,2,6)
SIZE={PARAM:HEAD.size+96*3*6+48*96*10,ARRAY:HEAD.size+19600*96*10}


def check(condition):
    if not condition:
        raise ArithmeticError("packet does not match the declared profile")


def header(kind):
    return HEAD.pack(kind,*CUTS,0)


def read(body,kind,compressed,digest):
    check(kind in SIZE and sha256(body).digest()==digest)
    if compressed:
        state=zlib.decompressobj()
        body=state.decompress(body,SIZE[kind]+1)
        check(state.eof and not state.unused_data and not state.unconsumed_tail)
    check(len(body)==SIZE[kind] and body[:HEAD.size]==header(kind))
    return body


if __name__=="__main__":
    data=read(sys.stdin.buffer.read(),sys.argv[1].encode("ascii"),int(sys.argv[2]),bytes.fromhex(sys.argv[3]))
    sys.stdout.buffer.write(sha256(data).digest())
