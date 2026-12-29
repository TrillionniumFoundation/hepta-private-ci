"""Unchanged candidate objective and reverse guards, then atomic publication."""
from full_update_contract import *

def emit_update_score(a):
    base=[('before','mutbuf'),('post','mutbuf'),('rate','i64'),('status','u32')]
    v=a.function('full_update_gate',base,result='u32')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'loss',
             [v[k] for k,_ in base],'post_failed',[])
    v=a.block('loss',base)
    decrease=a.sub(a.load(v['before'],a.c(FULL_LOSS_AT)),a.load(v['post'],a.c(FULL_LOSS_AT)))
    changed=a.load(v['before'],a.c(CHANGED_SCRATCH))
    zero=a.all([a.cmp('eq',v['rate'],a.c(0)),a.cmp('eq',changed,a.c(0)),a.cmp('eq',decrease,a.c(0))])
    improves=a.all([a.cmp('gt',v['rate'],a.c(0)),a.cmp('gt',changed,a.c(0)),
                    a.cmp('ge',decrease,a.c(MINIMUM_DECREASE_UNITS))])
    accepted=a.op('bool','bool.or',zero,improves)
    a.ret(a.op('u32','select',accepted,a.c(0,'u32'),a.c(5,'u32')))
    a.block('post_failed',[]);a.end(a.c(6,'u32'))

    base=[('p','readbuf'),('before','mutbuf'),('post','mutbuf'),('out','mutbuf'),('status','u32')]
    v=a.function('full_update_publish',base,result='')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'prefix',
             [v[k] for k,_ in base]+[a.c(0)],'done',[])
    fields=base+[('i','i64')];v=a.block('prefix',fields)
    a.store(v['out'],v['i'],a.load(v['before'],v['i']));v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(FULL_OUTPUT_WORDS)),'prefix',[v[k] for k,_ in fields],
             'parameters',[v[k] for k,_ in base])
    v=a.block('parameters',base)
    a.call('copy_input',v['p'],v['out'],a.c(PARAM_START),a.c(NEW_PARAMETERS),a.c(PARAMETERS),typ=None)
    a.jump('restart',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('restart',fields);a.store(v['out'],a.add(a.c(NEW_STATE),v['i']),a.c(Q//2))
    v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(STATE_WORDS)),'restart',[v[k] for k,_ in fields],
             'metadata',[v[k] for k,_ in base])
    v=a.block('metadata',base)
    a.store(v['out'],a.c(NEW_LOSS),a.load(v['post'],a.c(FULL_LOSS_AT)))
    a.store(v['out'],a.c(CHANGED_COORDINATES),a.load(v['before'],a.c(CHANGED_SCRATCH)))
    a.jump('done',[]);a.block('done',[]);a.end()

    base=[('p','readbuf'),('before','mutbuf'),('out','mutbuf'),('n','i64'),('rate','i64'),('status','u32')]
    v=a.function('full_update_score',base,result='u32',effects='read,write,alloc,trap')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'admit',
             [v[k] for k,_ in base],'failed',[v['status']])
    v=a.block('admit',base);valid=a.call('admit',v['p'],v['n'],typ='bool')
    a.branch(valid,'evaluate',[v[k] for k,_ in base],'bad_domain',[])
    v=a.block('evaluate',base)
    owner=a.op('buffer','buffer.new',a.c(FULL_WORK_WORDS*8,'usize'));post=a.op('mutbuf','borrow.mut',owner)
    status=a.call('full_pipeline',v['p'],post,v['n'],typ='u32')
    status=a.call('full_update_gate',v['before'],post,v['rate'],status,typ='u32')
    a.call('full_update_publish',v['p'],v['before'],post,v['out'],status,typ=None)
    a.op(None,'loan.end',post);a.op(None,'owner.drop',owner);a.ret(status)
    a.block('bad_domain',[]);a.ret(a.c(4,'u32'))
    v=a.block('failed',[('status','u32')]);a.end(v['status'])
