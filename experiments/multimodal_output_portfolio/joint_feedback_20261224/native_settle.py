"""Use the two verified images to book, settle, release and deliver Q24 requests."""
import ctypes
import hashlib
import json
from itertools import product
import numpy as np
from settle import UNIT,INVALID,settle,workload
from debit import PRICES,reserve
from native_debit import ROOT,digest,bind,require,ELF

SHARED='7b578ebdf2a84b6ead8a5f4f7a936bbc51efa3af60a746f669a8ef69996991e5'


def open_image(path):
    record=json.loads((ROOT/'settle-build.json').read_bytes())
    data=(json.dumps(workload(),separators=(',',':'))+'\n').encode()
    require(record['source']==digest(ROOT/'settle.hia') and record['shared']==digest(path)==SHARED
            and record['workload']==hashlib.sha256(data).hexdigest(),'image binding')
    require(record['core_admitted'] and not record['adopted'] and record['backend']=='hia-direct'
            and not record['external_assembler'] and not record['llvm'] and
            [x['claim'] for x in record['checks'] if x['status']=='proved']==
            ['core_admission','encoding_check','lowering_refinement'],'admission')
    lib=ctypes.CDLL(str(path.resolve()))
    fn=lib.settle
    fn.argtypes=[ctypes.c_uint32]*3
    fn.restype=ctypes.c_uint32
    require(digest(path)==SHARED,'image changed')
    return fn


def process(debit,settler,request,done,full,reader):
    if type(full)!=int or full not in (0,1) or len(done)!=4 or any(
       type(x)!=int or not 0<=x<2**32 for x in done):
        return None
    booking=reserve(debit,(0,)*4,request,15*UNIT)
    if booking is None:
        return None
    refunds=tuple(settler(x,y,full) for x,y in zip(request,done,strict=True))
    if max(refunds)>UNIT:
        return None
    balance=booking[1]+sum(k*v for k,v in zip(PRICES,refunds,strict=True))
    if reader is None:
        # Deadline arrived before any read. Release the reserved observation charge.
        return tuple(done),balance+UNIT
    return reserve(debit,done,reader(),balance)


def run(image,second,trace):
    debit=bind(image)
    fn=open_image(second)
    meta=json.loads((ROOT/'fill-trace.json').read_bytes())
    require(digest(trace)==meta['trace'] and meta['freeze']==digest(ROOT/'fill-freeze.json'),'paths')
    for row in workload()['cases']:
        require(fn(*row['arguments'])==row['expected']['values'][0],'sample')
    edges=[0,1,2,3,UNIT//2,UNIT-1,UNIT,UNIT+1,2**31-1,2**31,2**32-1]
    coverage=0
    for a,b,h in product(edges,repeat=3):
        require(fn(a,b,h)==settle(a,b,h),'edge')
        coverage+=1
    rng=np.random.default_rng(7025)
    for request in rng.integers(0,UNIT+1,size=16384).tolist():
        for full in (0,1):
            n=request//(2-full)
            for applied in (n,n+1,max(0,n-1)):
                require(fn(request,applied,full)==settle(request,applied,full),'rounding boundary')
                coverage+=1
    data=np.fromfile(trace,dtype='<u4').reshape(-1,19)
    require(len(data)==meta['settled'],'size')
    reads=returned=bad=mutations=0
    counts=[0,0]
    def paid(*args):
        counts[0]+=1
        return debit(*args)
    def settle_count(*args):
        counts[1]+=1
        return fn(*args)
    def forbidden():
        raise AssertionError('read on invalid receipt')
    for z in data:
        k,c,*d=map(int,z)
        request,done,late,swapped=d[:4],d[4:8],d[8:12],d[12:16]
        left=d[-1]
        def read():
            nonlocal reads
            reads+=1
            return late
        actual=process(paid,settle_count,request,done,k,read if c else None)
        total=tuple(x+y for x,y in zip(done,late,strict=True))
        require(actual==(total,left) and sum(x*y for x,y in zip(total,PRICES,strict=True))
              +left+c*UNIT==16*UNIT,'reconciliation')
        returned+=int(done!=request)
        if c:
            wrong=process(debit,fn,request,done,k,lambda:swapped)
            bad+=int(wrong is None)
        for j in range(4):
            alt=done.copy()
            alt[j]+=1
            require(process(debit,fn,request,alt,k,forbidden) is None,'all-or-nothing')
            mutations+=1
    require(bad==meta['swapped_invalid'] and reads==len(data)-meta['early'] and
          counts==[4*(len(data)+reads),4*len(data)],'totals')
    print(json.dumps(dict(image=SHARED,debit=ELF,trace=meta['trace'],rows=len(data),
                 reads=reads,early=meta['early'],settle_calls=counts[1],debit_calls=counts[0],
                 released_nonzero=returned,invalid_swaps=bad,rejected_before_read=mutations,
                 workload=len(workload()['cases']),boundary=coverage,mismatch=0),indent=2))


if __name__=='__main__':
    from pathlib import Path
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
