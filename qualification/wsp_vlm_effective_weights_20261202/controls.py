"""Independent arithmetic controls; no released tensor or model execution."""
from fractions import Fraction
import json
import platform
import struct
import sys
import numpy as np
import weight_arithmetic as w


def exact_bfloat(word):
    return Fraction(struct.unpack("<f",struct.pack("<I",int(word)<<16))[0])


def main():
    base=np.arange(0x7F7F,dtype="<u4")
    mid=(base<<16)+0x8000
    assert np.array_equal(w.round_bf16(mid-1),base)
    assert np.array_equal(w.round_bf16(mid+1),base+1)
    assert np.array_equal(w.round_bf16(mid),base+(base&1))
    assert np.array_equal(w.round_bf16(mid|0x80000000),(base+(base&1))|0x8000)
    points=np.asarray([0,0x8000,1,0x8001,0x007F,0x0080,0x3F80,0xBF80,0x7F7F,0xFF7F],dtype="<u2")
    assert w.exact_bf16_inner(points,points[::-1]) == sum((exact_bfloat(a)*exact_bfloat(b) for a,b in zip(points,points[::-1])),Fraction(0))
    for width,words in ((16,points),(32,points.astype("<u4")<<16)):
        modular=w.word_mod(words,width)
        for i,word in enumerate(points):
            value=exact_bfloat(word)
            assert int(modular[i])==value.numerator*pow(value.denominator,-1,w.PRIME)%w.PRIME
    for size in range(1,9):
        matrix=np.eye(size,dtype=np.int64)
        matrix[-1,0]=2
        rank,r,c=w.rank_and_pivots(matrix)
        assert rank==size and w.determinant(matrix[np.ix_(r,c)])!=0
    rank,_,_=w.rank_and_pivots(np.outer(np.arange(1,9),np.arange(1,9)))
    assert rank==1
    print(json.dumps({"status":"PASS","adjacent_nonnegative_BF16_pairs":32639,"four_boundary_checks_per_pair":True,
                      "released_model_or_edit_access":False,"model_forwards":0,"python":sys.version,"numpy":np.__version__,
                      "platform":platform.platform()}))


if __name__=="__main__":main()
