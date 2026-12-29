"""Run one observer transition OR one consumer, not a whole sequence."""
import json
from pathlib import Path
import sys
import numpy as np

from .store import check,read,publish,consume
from ..online_cell_20261228.controller import propose
from ..internal_edit_20261228.local import Local
from ..renewal_evidence_20261228.program import encode


def pack(block,span):
    check(type(block) is list and len(block)>0,'batch')
    y = np.full((len(block),span),-1,dtype=np.int8)
    allow = np.zeros(y.shape+(4,),np.float32)
    signal = np.zeros_like(allow)
    for i,row in enumerate(block):
        check(len(row)<=span and all(type(v) is int and v in (0,1) for v in row),'observations')
        y[i,:len(row)] = row
        signal[i,:len(row),i%4] = 2*y[i,:len(row)]-1
        allow[i,:,i%4] = 1
    return y,encode(signal,abs(signal),np.zeros_like(signal),allow)


def advance(root,index,pin,source,receipt,models,drives,parent,drive,size,block,more):
    seen = 0 if index==0 else 8+16*(index-1)
    check(type(index) is int and 0<=index<=8,"cursor")
    span = 8 if index==0 else min(16,128-seen)
    y,x = pack(block,span)
    active = np.array(more)
    check(active.shape==(len(block),) and active.dtype==np.bool_ and seen+span<=128,
          'end flags or stream length')
    check(not np.any(active & (y[:,-1]<0)),'incomplete active stream')
    selected = active.copy()
    consumed = {}
    state = None
    if index==0:
        check(pin==receipt=='' and np.all(active),'missing initialization')
    else:
        old = read(root,'version',index-1,pin,source)
        use = read(root,'use',index-1,receipt,source)
        check(str(use['version'])==pin and str(old['parent'])==parent
              and str(old['drive'])==drive and str(old['size'])==size
              and old['labels'].shape==(len(y),seen),'identity or time changed')
        check(np.array_equal(old['active'],y[:,0]!=-1) and
              np.array_equal(old['active'],use['active']),'stream mismatch')
        state = old['state']
    with Local(Path(models)/size,Path(drives)/size,drive) as m:
        check(m.identity==parent and m.size==size,'wrong parent')
        h,heads,terminal = m.forward(x,state)
        check(m.used==set(m.tensors) and m.modified=={'blocks.0.drive.weight'},'path')
        lanes = np.arange(len(y))%4
        base = heads['PRED'][np.arange(len(y)),:,lanes]
        if index:
            # First forecast was actually read by the intervening process.
            # Each remaining forecast reads h[t-1]. Labels score predictions only.
            candidate = np.column_stack((use['scores'],
                        np.sum(h[:,:-1]*old['row'][:,None],axis=-1)+old['offset'][:,None]))
            frozen = np.column_stack((old['parent_read'],base[:,:-1]))
            actual = np.where(old['selected'][:,None],candidate,frozen)
            check(np.array_equal(actual[:,0],use['chosen']),'incorrect adoption')
            gain = np.where(y>=0,(np.clip(frozen,0,1)-y)**2-(np.clip(candidate,0,1)-y)**2,0.)
            selected = active & (gain.sum(axis=1)>0.)
            consumed = dict(observed=y,candidate=candidate,control=frozen,adopted=actual)
            h = np.concatenate((old['history'],h),axis=1)
            y = np.column_stack((old['labels'],y))
        w = np.zeros((len(y),h.shape[2]),np.float32)
        b = np.zeros(len(y),np.float32)
        mem,learn = (m.weight('heads.'+k+'.weight') for k in ('MEM','LEARN'))
        for i in np.flatnonzero(active):
            check((y[i]>=0).all(),'missing prefix')
            _,rows,bias,_ = propose(y[i],h[i],mem[lanes[i]],learn[lanes[i]])
            w[i],b[i] = rows[-1],bias[-1]
        data = dict(index=index,source=source,drive=drive,parent=parent,size=size,
                    previous=pin,receipt=receipt,state=np.asarray(terminal),history=h,labels=y,
                    parent_read=base[:,-1],row=w,offset=b,selected=selected,active=active,**consumed)
        return publish(root,'version',index,data)


if __name__=='__main__':
    obj = json.load(sys.stdin)
    cmd = obj.pop('mode')
    if cmd not in ('consume','advance'):
        raise ValueError('bad role')
    print((consume if cmd=='consume' else advance)(**obj))
