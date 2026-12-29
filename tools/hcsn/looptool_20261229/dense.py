"""Optional independent 208-tensor read. Cold start on each hop, carry raw words forward."""
import numpy as np
from ..multihop_20261229.facts import START,encode,decode,check
from .bank import F,DEST


def verify(bank,query,indexed,offset=0.,seed=None):
    model=bank.physical(offset=offset,seed=seed)
    batch=32
    subject,rels=query
    trace=[]
    carried=None
    peak=0.
    passes=0
    for r in rels:
        item=[(subject,(r,))]
        address=encode(item)
        if carried is not None:
            address[0,0,START:START+32]=carried
        h,_,_=model.forward(np.zeros((batch,1,32),F),address=np.repeat(address,batch,axis=0))
        check(len(model.used)==208,'missing tensors')
        passes+=1
        out=decode(h[:1],item)[0]
        check(all(v==out for v in decode(h,item*batch)),'inconsistent replicas')
        if not out:
            break
        subject=out[0]
        trace.append(subject)
        carried=h[0,0,DEST].copy()
        peak=max(peak,float(abs(abs(carried)-1.).max()))
    check(tuple(trace)==indexed,'physical and compact paths disagree')
    return dict(matched=True,repeated_batch=batch,tensors=len(model.used),passes=passes,
                max_bit_error=peak,parent=model.parent,physical_sha256=model.digest())
