"""Small model-independent Python controls. No files, voices, host commands or HIA."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from openmic_filter import descriptor, score, ranks, Gate, BAD, T

def check():
    bad = [None, [], "clip", bytes(480), bytes(481), b"\x02\x07"*4000, bytes(128002)]
    for x in bad:
        if descriptor(x) is not None:
            raise AssertionError("invalid signal")
    for fn in (lambda: Gate([b"x"]*360,[b"y"]*120),
               lambda: ranks([(1,2,3,BAD)]*120), lambda: ranks([(1,2,3,4)]*119)):
        try:
            fn()
        except ValueError:
            continue
        raise AssertionError("invalid accepted")
    if ranks([(i,)*4 for i in range(120)]) != (96,)*4:
        raise AssertionError("quantile")
    bank = np.zeros((3,T,27))
    bank[:,:,0] = np.linspace(-.5,.5,T)
    q = score(bank,bank)
    r = score(bank[:,::-1],bank)
    if not (q[0] == 0 < r[0] and q[-1] == r[-1] == 0):
        raise AssertionError("frame order")
    if score(None,bank) != (BAD,)*4:
        raise AssertionError("abstain")
    print("openmic synthetic controls passed")

if __name__ == "__main__":
    check()
