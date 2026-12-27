"""Q24 admission of actual first decisions, followed by funded cues and late controls."""
from pathlib import Path
import json
import numpy as np
from debit import UNIT,PRICES,reserve
from native_debit import bind,require,ROOT,digest,ELF

CAP=16*UNIT


def execute(fn,fee,first,second,read):
    # Commit to a paid observation by reserving its complete price at the outset.
    if fee not in range(16) or (second is None and fee):
        return None
    booked=fee*UNIT
    state=reserve(fn,(0,)*4,first,CAP-booked)
    if state is None:
        return None
    prior,balance=state
    if second is None:
        return state
    received=read(second)
    return reserve(fn,prior,received,balance)


def run(image,trace,record=None):
    fn=bind(image)
    r=json.loads((record or ROOT/'forward-results.json').read_bytes())
    require(digest(trace)==r['trace'],'frozen paths')
    data=np.fromfile(trace,dtype='<u4').reshape(-1,11)
    require(len(data)==r['execution']['first'],'size')
    calls=reads=stopped=late=0
    def count(*args):
        nonlocal calls
        calls+=1
        return fn(*args)
    def observe(z):
        nonlocal reads
        reads+=1
        return z
    def forbidden(z):
        raise AssertionError('unfunded observation')
    for item in data:
        paid,fee,*steps,left=map(int,item)
        a,b=tuple(steps[:4]),tuple(steps[4:])
        require(paid in (0,1) and (paid or sum(b)==0),'stopped')
        act=execute(count,fee*paid,a,b if paid else None,observe)
        total=tuple(u+v for u,v in zip(a,b))
        require(act==(total,left) and sum(i*j for i,j in zip(total,PRICES))+fee*paid*UNIT+left==CAP,
                'accounting')
        # An excessive first commitment or an unaffordable observation must not reach the reader.
        require(execute(fn,1,(0,0,0,UNIT),b,forbidden) is None,'observation price')
        require(execute(fn,fee,(UNIT,UNIT,UNIT,0),b,forbidden) is None,'first')
        if paid:
            require(execute(fn,fee,a,(UNIT+1,0,0,0),lambda z:z) is None,'late amount')
            late+=1
        else:
            stopped+=1
    require(reads==r['execution']['buy']==late and stopped==r['execution']['stop'] and
            calls==4*(len(data)+reads),'replay')
    print(json.dumps(dict(rows=len(data),reads=reads,stop=stopped,shared=ELF,trace=r['trace'],
      refused_before_read=2*len(data),rejected_late=late,calls=calls,mismatch=0),indent=2))


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
