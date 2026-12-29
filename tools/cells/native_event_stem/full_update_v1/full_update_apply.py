"""Canonical masked AXPY into a fresh private candidate request."""
from full_update_contract import *

def emit_update_apply(a):
    base=[('p','readbuf'),('w','mutbuf'),('candidate','mutbuf'),('n','i64'),('rate','i64'),('status','u32')]
    v=a.function('full_update_apply',base,result='u32')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'copy',
             [v[k] for k,_ in base],'failed',[v['status']])
    v=a.block('copy',base)
    count=a.add(a.c(EVENT_START),a.mul(v['n'],a.c(ROW_WORDS+HEADS)))
    a.call('copy_input',v['p'],v['candidate'],a.c(0),a.c(0),count,typ=None)
    a.store(v['candidate'],a.c(0),a.c(FULL_VERSION))
    fields=base+[('i','i64'),('changed','i64')]
    a.jump('coordinate',[v[k] for k,_ in base]+[a.c(0),a.c(0)])
    v=a.block('coordinate',fields)
    allowed=[]
    for spec in frozen_blocks().values():
        frozen=a.all([a.cmp('ge',v['i'],a.c(spec['start'])),
                      a.cmp('lt',v['i'],a.c(spec['start']+spec['words']))])
        allowed.append(a.op('bool','bool.not',frozen))
    a.branch(a.all(allowed),'write',[v[k] for k,_ in fields],
             'next',[v[k] for k,_ in fields])
    v=a.block('write',fields);at=a.add(a.c(PARAM_START),v['i'])
    old=a.load(v['p'],at);g=a.load(v['w'],a.add(a.c(FULL_GRAD_START),v['i']))
    value=a.sub(old,a.qm(v['rate'],g));a.store(v['candidate'],at,value)
    v['changed']=a.add(v['changed'],a.select(a.cmp('eq',value,old),a.c(0),a.c(1)))
    a.jump('next',[v[k] for k,_ in fields])
    v=a.block('next',fields);v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(PARAMETERS)),'coordinate',[v[k] for k,_ in fields],
             'done',[v['w'],v['changed']])
    v=a.block('done',[('w','mutbuf'),('changed','i64')])
    a.store(v['w'],a.c(CHANGED_SCRATCH),v['changed']);a.ret(a.c(0,'u32'))
    v=a.block('failed',[('status','u32')]);a.end(v['status'])
