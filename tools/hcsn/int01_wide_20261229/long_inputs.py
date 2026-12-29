"""Deterministic random arithmetic probes. There are no labels and no policy actions."""
from hashlib import sha256
from math import isqrt
import struct

Q=1<<24
LENGTH=32
SEED=b'hcsn.live.partial.f32-state.32.20261229.v1'


def inputs():
    rows=[]
    for i in range(LENGTH):
        # Use the same context just before and after the head switch and at the end.
        source=3 if i in (15,16,31) else i
        bits=struct.unpack('<16H',sha256(SEED+bytes([source])).digest())
        visible=[(v-32768)*512 if j<4 else v*256 for j,v in enumerate(bits)]
        rows.append(visible+[isqrt(Q*Q-x*x) for x in visible])
    return rows
