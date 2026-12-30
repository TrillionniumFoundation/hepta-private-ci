"""Route a request, parse spans, split a private scratch branch and read it back. No actuators."""
import json,sys
from pathlib import Path
from hashlib import sha256
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from intent_field.field import TASKS,load_cached,drive,features,state_scores,select,weights
from task_parse import parse
from task_memory import Memory


def require(ok):
    if not ok:
        raise ValueError('inconsistent request trace')


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def call(memory,event,now,status):
    result=memory.apply(event,now=now)
    require(result['status']==status and result['authority']=='DENY_ALL' and not result['executed'])
    return result


def remember(task,slots,mode='weights'):
    memory=Memory(mode)
    parent=dict(device='desk',session='private')
    child=dict(device='handset',session='review')
    call(memory,dict(parent,op='open',rev=0,request=1),0,'opened')
    r=1
    for k,v in slots.items():
        event=dict(parent,task=task,slot=k,value=v,ttl=30,request=r+1,rev=r,op='put')
        r=call(memory,event,1,'stored')['rev']
    call(memory,dict(parent,op='fork',request=r+1,rev=r,child_device=child['device'],
                     child_session=child['session']),2,'forked')
    if r>1:
        r=call(memory,dict(parent,op='restore',request=r+2,rev=r,source_rev=1),3,'restored')['rev']
    require(not call(memory,dict(parent,task=task,op='recall',rev=r,request=r+3),3,'recalled')['slots'])
    recalled=call(memory,dict(child,task=task,op='recall',rev=1,request=1),4,'recalled')['slots']
    require(recalled==slots)
    require(not call(memory,dict(child,task=task,op='recall',rev=1,request=2),31,'recalled')['slots'])
    return recalled


def consume(task,text,mode='weights'):
    if task is None:
        return dict(task=None,slots={},spans=[],review=[],status='unresolved_intent',
                    authority='DENY_ALL',executed=False)
    result=parse(task,text)
    require(result['task']==task and result['authority']=='DENY_ALL' and not result['executed'])
    slots=remember(task,result['slots'],mode)
    require(slots=={r['slot']:text[r['start']:r['end']] for r in result['spans']})
    result.update(slots=slots,status='review' if result['review'] else 'draft')
    return result


class RequestOrgan:
    def __init__(self):
        self.cut,self.w=weights()
        self.model=load_cached()

    def read(self,text):
        x=drive(text,self.model)
        s,n=state_scores(x,self.model,'hia48')
        q=features(x,s,self.cut)
        z=self.w@q
        idx=[select(t) for t in z]
        return idx,n

    def __call__(self,text,version='both'):
        if version not in ('base','both') or type(text) is not str or len(text)>4096:
            raise ValueError('check text or version')
        idx,calls=self.read(text)
        i=idx[-1] if version=='both' else idx[0]
        result=consume(TASKS[i] if i>=0 else None,text)
        result.update(hia_calls=calls,version=version)
        return result


if __name__=='__main__':
    print(encode(RequestOrgan()(*sys.argv[1:])).decode())
