"""Finite-window native reverse control and transactional byte publication."""
from full_contract import *

def emit_pipeline(a,scope):
    base=[('p','readbuf'),('w','mutbuf'),('n','i64')]
    v=a.function('full_pipeline',base,result='u32')
    a.call('full_zero',v['w'],a.c(0),a.c(FULL_WORK_WORDS),typ=None)
    status=a.call('compute',v['p'],v['w'],v['n'],typ='u32')
    a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'init',[v[k] for k,_ in base],'forward_invalid',[])
    v=a.block('init',base)
    a.call('full_zero',v['w'],a.c(FULL_GRAD_START),a.c(FULL_WORK_WORDS-FULL_GRAD_START),typ=None)
    fields=base+[('t','i64')]
    a.jump('event',[v[k] for k,_ in base]+[a.sub(v['n'],a.c(1))])
    v=a.block('event',fields)
    status=a.call('full_heads',v['p'],v['w'],v['n'],v['t'],typ='u32')
    a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'layers' if scope=='all' else 'next',[v[k] for k,_ in fields],'reverse_invalid',[])
    if scope=='all':
        v=a.block('layers',fields)
        status=a.call('full_reverse_event',v['p'],v['w'],v['n'],v['t'],typ='u32')
        a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'next',[v[k] for k,_ in fields],'reverse_invalid',[])
    v=a.block('next',fields);last=a.cmp('eq',v['t'],a.c(0));v['t']=a.sub(v['t'],a.c(1))
    a.branch(last,'mean_start',[v['w'],v['n']],'event',[v[k] for k,_ in fields])
    v=a.block('mean_start',[('w','mutbuf'),('n','i64')])
    mf=[('w','mutbuf'),('n','i64'),('i','i64')]
    a.jump('mean',[v['w'],v['n'],a.c(FULL_GRAD_START)])
    v=a.block('mean',mf);a.store(v['w'],v['i'],a.div(a.load(v['w'],v['i']),v['n']));v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('le',v['i'],a.c(FULL_LOSS_AT)),'mean',[v[k] for k,_ in mf],'done',[])
    a.block('done',[]);a.ret(a.c(0,'u32'))
    a.block('forward_invalid',[]);a.ret(a.c(2,'u32'));a.block('reverse_invalid',[]);a.end(a.c(3,'u32'))

    base=[('w','mutbuf'),('out','mutbuf'),('status','u32')]
    v=a.function('full_publish',base,result='')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'copy',[v['w'],v['out'],a.c(0)],'done',[])
    fields=[('w','mutbuf'),('out','mutbuf'),('i','i64')];v=a.block('copy',fields)
    a.store(v['out'],v['i'],a.load(v['w'],v['i']));v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(FULL_OUTPUT_WORDS)),'copy',[v[k] for k,_ in fields],'done',[])
    a.block('done',[]);a.end()

def emit_entry(a,scope):
    base=[('p','readbuf'),('out','mutbuf')]
    v=a.function('event_full_credit' if scope=='all' else 'event_head_credit',base,result='u32',effects='read,write,alloc,trap')
    plen=a.op('usize','buffer.len',v['p']);olen=a.op('usize','buffer.len',v['out'])
    checks=[a.op('bool','compare.ge',plen,a.c(EVENT_START*8,'usize')),a.op('bool','compare.eq',olen,a.c(FULL_OUTPUT_WORDS*8,'usize'))]
    a.branch(a.all(checks),'header',[v[k] for k,_ in base],'invalid',[])
    v=a.block('header',base);n=a.load(v['p'],a.c(1));checks=[a.cmp('ge',n,a.c(1)),a.cmp('le',n,a.c(MAX_EVENTS))]
    for i,value in enumerate((FULL_VERSION,None,D,L,INPUT,HEADS,PARAMETERS,40)):
        if value is not None:checks.append(a.cmp('eq',a.load(v['p'],a.c(i)),a.c(value)))
    fields=base+[('n','i64')]
    a.branch(a.all(checks),'extent',[v[k] for k,_ in base]+[n],'invalid',[])
    v=a.block('extent',fields)
    needed=a.mul(a.add(a.c(EVENT_START),a.mul(v['n'],a.c(ROW_WORDS+HEADS))),a.c(8))
    plen=a.op('i64','int.cast',a.op('usize','buffer.len',v['p']),attrs={'mode':'checked'})
    a.branch(a.cmp('eq',plen,needed),'admit',[v[k] for k,_ in fields],'invalid',[])
    v=a.block('admit',fields);valid=a.call('admit',v['p'],v['n'],typ='bool')
    ts=a.add(a.c(EVENT_START),a.mul(v['n'],a.c(ROW_WORDS)))
    targets=a.call('range_valid',v['p'],ts,a.mul(v['n'],a.c(HEADS)),a.c(-Q),a.c(Q),typ='bool')
    a.branch(a.all([valid,targets]),'run',[v[k] for k,_ in fields],'invalid',[])
    v=a.block('run',fields);owner=a.op('buffer','buffer.new',a.c(FULL_WORK_WORDS*8,'usize'))
    work=a.op('mutbuf','borrow.mut',owner)
    status=a.call('full_pipeline',v['p'],work,v['n'],typ='u32')
    a.call('full_publish',work,v['out'],status,typ=None)
    a.op(None,'loan.end',work);a.op(None,'owner.drop',owner);a.ret(status)
    a.block('invalid',[]);a.end(a.c(1,'u32'))
