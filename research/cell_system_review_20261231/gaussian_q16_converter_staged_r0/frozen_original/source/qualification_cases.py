"""Frozen deterministic panel; authored, not yet executed."""
import struct
from reference import Q,K,HALF_BITS,ONE_BITS,canonical_input,half_grid_bits
OUT_BEFORE=bytes((0xa5+17*i)&255 for i in range(128))
WORK_BEFORE=bytes((0x5a+29*i)&255 for i in range(64))
FAMILIES=((1,'half_grid_neighbors',393216),(2,'low_exponent_extremes',2010),
 (3,'high_exponent_extremes',38),(4,'half_and_one_neighbors',6),
 (5,'invalid_bits',11),(6,'valid_tag_combinations',279),(7,'invalid_header',13))
STANDARD_COUNT,SPECIAL_COUNT,TOTAL_ABI_CALLS=395573,11,395584

def standard_cases():
    for k in range(2*K):
        for side in (-1,0,1):
            yield 1,3*k+side+1,canonical_input(half_grid_bits(k)+side),OUT_BEFORE,WORK_BEFORE
    for exponent in range(1005):
        for i,fraction in enumerate((0,(1<<52)-1)):
            yield 2,2*exponent+i,canonical_input((exponent<<52)|fraction),OUT_BEFORE,WORK_BEFORE
    for exponent in range(1005,1024):
        for i,fraction in enumerate((0,(1<<52)-1)):
            yield 3,2*(exponent-1005)+i,canonical_input((exponent<<52)|fraction),OUT_BEFORE,WORK_BEFORE
    for i,bits in enumerate((HALF_BITS-1,HALF_BITS,HALF_BITS+1,ONE_BITS-1,ONE_BITS,ONE_BITS+1)):
        yield 4,i,canonical_input(bits),OUT_BEFORE,WORK_BEFORE
    invalid=(0x8000000000000000,0x8000000000000001,0x8010000000000000,
      0xbff0000000000000,0x7ff0000000000000,0xfff0000000000000,
      0x7ff8000000000000,0x7ff0000000000001,0xfff8000000000001,
      0x7fefffffffffffff,ONE_BITS+1)
    for i,bits in enumerate(invalid):
        yield 5,i,canonical_input(bits),OUT_BEFORE,WORK_BEFORE
    index=0
    for depth in range(5):
        for prefix in range(1<<depth):
            for word in (Q//4,Q//2,3*Q//4):
                for bits in (0x3fd0000000000000,HALF_BITS,0x3fe8000000000000):
                    yield 6,index,canonical_input(bits,word,depth,prefix),OUT_BEFORE,WORK_BEFORE
                    index+=1
    mutations=((0,0),(1,0),(1,2),(2,Q-1),(3,K-1),(4,Q//4-1),(4,3*Q//4+1),
      (5,5),(5,(1<<64)-1),(6,1),(6,16),(8,1),(9,1))
    for i,(field,value) in enumerate(mutations):
        src=bytearray(canonical_input(HALF_BITS,depth=4 if i==10 else 0))
        struct.pack_into('<Q',src,8*field,value)
        yield 7,i,bytes(src),OUT_BEFORE,WORK_BEFORE

def special_cases():
    src=canonical_input(HALF_BITS)
    lengths=((79,128,64),(81,128,64),(129,128,64),(80,127,64),
      (80,129,64),(80,128,63),(80,128,65),(80,128,129))
    for i,(a,b,c) in enumerate(lengths):
        yield {'index':i,'lengths':(a,b,c),'source':(src+bytes(129))[:a],
          'output':(OUT_BEFORE+bytes(129))[:b],'work':(WORK_BEFORE+bytes(129))[:c],
          'expected_abi':1 if max(a,b,c)>128 else 0,
          'expected_core':0 if max(a,b,c)>128 else 0xffffffff}
    for i,pair in enumerate(((0,1),(0,2),(1,2)),8):
        yield {'index':i,'lengths':(80,128,64),'source':src,'output':OUT_BEFORE,
          'work':WORK_BEFORE,'alias_pair':pair,'expected_abi':4,'expected_core':0}
