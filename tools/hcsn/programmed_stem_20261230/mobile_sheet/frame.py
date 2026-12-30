"""Replay the fixed proposal bytes only. Does not rerun the upstream language model."""
from hashlib import sha256
from struct import pack
import sys

MODEL='1a0717a44db7bf9491f1aca494a2607767f10e5255e016359791ec4f956e13df'
FRAME='a60e9196ade76a1a146733178f232f244ccc694dc8c42f13dced7b0d3f2f8fa8'


def frame():
    pairs=b''.join(pack('bb',op,col) for _ in range(4) for col in range(4) for op in range(6))
    data=b'HSTABLE1'+bytes.fromhex(MODEL)+pairs
    if len(data)!=232 or sha256(data).hexdigest()!=FRAME:
        raise ValueError('unexpected proposal bytes')
    return data


if __name__=='__main__':
    if len(sys.argv)!=1:
        raise SystemExit('python3 -B frame.py')
    sys.stdout.buffer.write(frame())
