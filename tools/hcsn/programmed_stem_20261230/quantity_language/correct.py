"""A residual phrase table and context edit. The previous table stays intact."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import zlib
from vocab import field as parent,body as original,parameter,ROLES,VOCAB as base
import numpy as np
ADD="""IN|放入|放进|放回|补回
SELL|selling
BUY|buying|买|购
OUT|giving|using|分走|花费了
TOTAL|共有|总和|共|合起来
DISC|discounted|折后|降了|减价
CHANGE|change back|找零|找回|找给|找钱
END|还余
START|本来|原先"""
VOCAB=base+'\n'+ADD
def body():return original()+zlib.compress(ADD.encode(),9)
def field():
    a=parent().ravel()
    tail=zlib.compress(ADD.encode(),9)
    extension=np.unpackbits(np.frombuffer(len(tail).to_bytes(2,'little')+tail,'u1'),bitorder='little')
    offset=(len(original())+2)*8
    assert len(extension)+offset<=len(a)-7168
    a[offset:offset+len(extension)]=extension
    words=a[-7168:].reshape(-1,14)
    for i in range(512):
        if i&32 and not i&256 and ROLES[i&15] in ('IN','OUT'):
            # In an available-space frame, allocating consumes free space.
            words[i,:3]=((3-(parameter(i)&7))>>np.arange(3))&1
    return a.reshape(-1,28)
if __name__=='__main__':
    t=field()
    print(len(body()),VOCAB.count('|'),int((t!=parent()).sum()),int((t!=parent()).any(1).sum()))
