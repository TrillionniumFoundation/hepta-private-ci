"""Strictly past free probabilities. Match each actual Q24 state transition with integer arithmetic."""
import ctypes as ct
from hashlib import sha256

from dialogue_text import token
from forest_live import NativeForest,encode
from stack_host import descriptor
from trace_text import ONE
from trace_source import check,dump,pin

MID=8*ONE
OPTIONS=("instant","last","slow","dual","wide")
NARROW=OPTIONS[:-1]


class Tree:
    def __init__(self,api,forest):
        self.fn=api.buffers["forest"]
        self.data=encode(forest)
        self.raw=ct.create_string_buffer(self.data,len(self.data))

    evaluate=NativeForest.evaluate

    def verify(self):
        check(self.raw.raw==self.data,"unchanged tree")


def memory(old,value,weight,api):
    result=api.f["temporal_q24"](old+MID,value+MID,weight,1)-MID
    check(result==(old*weight+value)//(weight+1) and 0<=result<=ONE,"time trace")
    return result


def l1(a,b):
    return sum(abs(v-w) for v,w in zip(a,b,strict=True))


def current(row,values):
    words=token(row[5])
    peak,nextprob,third=sorted(values,reverse=True)[:3]
    winner=values.index(peak)
    margin=min(abs(2*x-ONE) for x in values)
    spread=sum(p*(ONE-p) for p in values)//ONE
    common=[margin,peak,nextprob,peak-nextprob,winner,sum(2*p>=ONE for p in values),
            spread,row[3],len(words),len(set(words))]
    extra=[third,sum(values),len(row[5]),int("?" in words),sum(w.isdecimal() for w in words)]
    return common,extra


def one_lag(common,values,state):
    leader=state.index(max(state))
    return common+[state[common[4]],state[leader],leader,l1(values,state),sum(state)]


def features(api,free,scores):
    check(api.inventory==descriptor(),"loaded images")
    observed={name:[] for name in OPTIONS}
    trace=sha256()
    latest=None
    clock=-1
    updates=0
    subjects=0
    for row,v in zip(free,scores,strict=True):
        age=row[3]
        if not age:
            check(latest!=row[2],"subject order")
            last=[0]*len(v)
            fast=last[:]
            slow=last[:]
            latest=row[2]
            clock=0
            subjects+=1
        check(row[2]==latest and age==clock and all(0<=x<=ONE for x in v),"before observation")
        common,rest=current(row,v)
        leader=common[4]
        observed["instant"].append(common+rest)
        observed["last"].append(one_lag(common,v,last))
        observed["slow"].append(one_lag(common,v,slow))
        dual=common+[fast[leader],slow[leader],l1(v,fast),l1(v,slow),l1(fast,slow)]
        observed["dual"].append(dual)
        observed["wide"].append(dual+rest+v+fast+slow)
        trace.update(dump([age,v,fast,slow]))
        # Updates are deliberately after extraction and need no history order or response.
        last=v
        fast=[memory(a,b,1,api) for a,b in zip(fast,v,strict=True)]
        slow=[memory(a,b,4,api) for a,b in zip(slow,v,strict=True)]
        updates+=2*len(v)
        clock+=1
    return observed,dict(states=trace.hexdigest(),subjects=subjects,updates=updates,dual_bytes=8*len(v),
                         dimensions={k:len(v[0]) for k,v in observed.items()})


def pack_tree(forest):
    # The new data may yield dyadics finer than 2^-64. Round once, ties to even.
    # Use a common power-of-two range adjustment across all terms, with a zero threshold.
    leaves=[node for tree in forest["trees"] for node in tree if len(node)==1]
    check(len(leaves)==1500,"leaf count")
    intercept=[forest["start"]]
    nodes=leaves+[intercept]
    peak=max(abs(node[0]) for node in nodes)
    scale=1
    while peak>2*scale:
        scale*=2
    changed=0
    for node in nodes:
        value=node[0]/scale
        result=round(value*(1<<64))/(1<<64)
        changed+=int(result!=value)
        node[0]=result
    forest["start"]=intercept[0]
    return dict(factor=scale,rounded=changed,code=pin(encode(forest)))
