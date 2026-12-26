"""A local learner receives 22 binary inclusion masks and status labels. No text or identifiers."""
import struct
import sys

TERMS=("cancel","change","exchange","return")


def check(x):
    if not x:
        raise ValueError("invalid retail cohort instruction")


def packet(mask,sign):
    check(0<=mask<16 and sign in (-1,0,1))
    return bytes([(sign+1)*16+mask])


def train(raw):
    check(len(raw)==22 and max(raw)<48)
    vector=[sum((v//16-1)*((v>>j)&1) for v in raw) for j in range(4)]
    return struct.pack("4b",*vector)


def sign(x):
    return int(x>0)-int(x<0)


def serialize(values):
    check(len(values)==4)
    return bytes([sum((sign(x)+1)*3**j for j,x in enumerate(values))])


def unpack(x):
    check(len(x)==1 and x[0]<81)
    return tuple(x[0]//(3**j)%3-1 for j in range(4))


if __name__=="__main__":
    sys.stdout.buffer.write(train(sys.stdin.buffer.read()))
