"""Supplement aggregate rebuilds with deterministic selector boundary tests."""
from audit import selected
from choose import choose,unpack,METHODS
from itertools import product
import struct

def record(delta):
    vals=[]
    for x in delta:vals.extend([max(0,x),max(0,-x)])
    return dict(votes=vals)

def test():
    assert choose([])==['locked','locked']
    for data in product((-1,0,1),repeat=8):
        records=[record(data[0:4]),record(data[4:])]
        wires=[struct.pack('>8I',*v['votes'])for v in records]
        assert all(len(w)==32 and unpack(w).ravel().tolist()==row['votes']for row,w in zip(records,wires))
        score=[data[i]+data[i+4]for i in range(4)]
        k=score.index(max(score))
        m=score.index(max(score[:3]))
        full,cheap=choose(wires)
        assert full==METHODS[k] and cheap==METHODS[m]
        result=selected('guard',dict(mode=full,local=records),1)
        strict=data[k]>data[1] and data[k+4]>data[5]
        assert result==(full if strict else 'locked')
        if result=='adaptive':assert full=='adaptive'
    print('PASS 6561 two-source vote profiles including ties, wire encoding and source veto')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    test()
