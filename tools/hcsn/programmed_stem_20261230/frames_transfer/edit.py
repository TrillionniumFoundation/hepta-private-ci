"""A single semantic operation changes one F32 question column. The hot read is an HCSN forward pass."""
from pathlib import Path
import sys,json,numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from domain import OPS,assign,run,sha,need
class Session:
    def __init__(self,weights):
        self._w=weights.copy()
        self._stack=[]
        self.serial=0
        self.ids,self.meta=run(self._w)
        self.ids.flags.writeable=False
    def ticket(self):
        return self.serial,self.meta['weight']
    def push(self,token,slot,op):
        need(token==self.ticket() and type(slot)==tuple and len(slot)==2)
        i,j=slot
        need(type(i)==type(j)==type(op)==int and 0<=i<11 and 0<=j<128 and 0<=op<len(OPS))
        old=int(self.ids[i,j])
        need(op!=old)
        target=self.ids.copy()
        target[i,j]=op
        desired=assign(target)
        need(desired.dtype==np.float32 and desired.shape==self._w.shape)
        changed=self._w.view('u4')!=desired.view('u4')
        need(np.flatnonzero(changed.any(axis=(0,1))).tolist()==[j])
        need(np.flatnonzero(changed.any(axis=(1,2))).tolist()==sorted((old,op)))
        before=self.meta
        backup=self._w[:,:,j].tobytes()
        # Build in a private buffer. Derive action IDs by physically reading the modified image.
        trial=self._w.copy()
        trial[:,:,j]=desired[:,:,j]
        ids,meta=run(trial)
        need(np.array_equal(target,ids) and trial.tobytes()==desired.tobytes())
        ids.flags.writeable=False
        report=dict(before=before['weight'],after=meta['weight'],read=meta['read'],min=meta['min'],
             changed_f32=int(changed.sum()),column_bytes=len(backup),slot=list(slot),
             previous=OPS[old],next=OPS[op],revision=self.serial+1)
        record=(object(),j,backup,before['weight'],meta['weight'])
        self._stack.append(record)
        self._w,self.meta,self.ids=trial,meta,ids
        self.serial+=1
        return record[0],report
    def pop(self,receipt):
        need(bool(self._stack) and receipt is self._stack[-1][0])
        _,j,data,old,new=self._stack[-1]
        need(sha(self._w.tobytes())==new)
        trial=self._w.copy()
        trial[:,:,j]=np.frombuffer(data,dtype='<f4').reshape(5,11)
        need(sha(trial.tobytes())==old)
        ids,meta=run(trial)
        need(meta['weight']==old)
        ids.flags.writeable=False
        self._w,self.ids,self.meta=trial,ids,meta
        self._stack.pop()
        self.serial+=1
        return old
    def export(self):return self._w.tobytes()

def failures(images):
    s=Session(images['final'][0])
    start=s.export()
    ticket=s.ticket()
    a,_=s.push(ticket,(9,11),0)
    b,_=s.push(s.ticket(),(9,12),0)
    need(s.export()==images['revised'][0].tobytes())
    n=0
    for f in (lambda:s.pop(a),lambda:s.push(ticket,(9,11),2)):
        try:f()
        except ValueError:n+=1
    s.pop(b);s.pop(a)
    need(s.export()==start and s.ticket()!=ticket)
    for f in (lambda:s.pop(b),lambda:s.push(ticket,(9,12),0),
              lambda:s.push(s.ticket(),(11,0),0),lambda:s.push(s.ticket(),(True,0),0)):
        try:f()
        except ValueError:n+=1
    need(n==6 and s.export()==start)
    return dict(denied=n,back_to_revised=True,back_to_final=True)
