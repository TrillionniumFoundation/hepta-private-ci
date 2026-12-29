"""Fresh full native objective and atomic finite-episode acceptance."""
from update_contract import *

def emit_update_objective(a):
    base=[('p','readbuf'),('post','mutbuf'),('w','mutbuf'),('n','i64'),('rate','i64'),('status','u32')]
    v=a.function('update_loss',base,result='u32')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'start',
             [v[k] for k,_ in base],'failed',[v['status']])
    v=a.block('start',base)
    fields=base+[('i','i64'),('sum','i64')]
    a.jump('head',[v[k] for k,_ in base]+[a.c(0),a.c(0)])
    v=a.block('head',fields)
    event=a.div(v['i'],a.c(HEADS));head=a.mod(v['i'],a.c(HEADS))
    at=a.add(a.c(HEADER_WORDS+L*D*len(STATIONS)+D),a.add(a.mul(event,a.c(TRACE_WORDS)),head))
    target=a.add(a.c(EVENT_START+ELIGIBILITY),a.add(a.mul(v['n'],a.c(ROW_WORDS)),v['i']))
    error=a.sub(a.load(v['post'],at),a.load(v['p'],target))
    a.branch(a.cmp('le',a.abs(error),a.c(64*Q)),'accumulate',
             [v[k] for k,_ in fields]+[error],'bad_error',[])
    v=a.block('accumulate',fields+[('error','i64')])
    v['sum']=a.add(v['sum'],a.div(a.qm(v['error'],v['error']),a.c(2)))
    v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.mul(v['n'],a.c(HEADS))),'head',
             [v[k] for k,_ in fields],'gate',[v['w'],v['n'],v['rate'],v['sum']])
    v=a.block('gate',[('w','mutbuf'),('n','i64'),('rate','i64'),('sum','i64')])
    loss=a.div(v['sum'],v['n']);a.store(v['w'],a.c(NEW_LOSS),loss)
    changed=a.load(v['w'],a.c(CHANGED_COORDINATES))
    decrease=a.sub(a.load(v['w'],a.c(LOSS_AT)),loss)
    unchanged=a.all([a.cmp('eq',v['rate'],a.c(0)),a.cmp('eq',changed,a.c(0)),a.cmp('eq',decrease,a.c(0))])
    improves=a.all([a.cmp('gt',v['rate'],a.c(0)),a.cmp('gt',changed,a.c(0)),
                    a.cmp('ge',decrease,a.c(MINIMUM_DECREASE_UNITS))])
    a.branch(a.op('bool','bool.or',unchanged,improves),'accepted',[],'declined',[])
    a.block('accepted',[]);a.ret(a.c(0,'u32'))
    a.block('declined',[]);a.ret(a.c(5,'u32'))
    a.block('bad_error',[]);a.ret(a.c(6,'u32'))
    v=a.block('failed',[('status','u32')]);a.end(v['status'])

    base=[('p','readbuf'),('w','mutbuf'),('n','i64'),('rate','i64'),('status','u32')]
    v=a.function('update_candidate_score',base,result='u32',effects='read,write,alloc,trap')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'domain',
             [v[k] for k,_ in base],'failed',[v['status']])
    v=a.block('domain',base);valid=a.call('admit',v['p'],v['n'],typ='bool')
    a.branch(valid,'copy',[v[k] for k,_ in base],'bad_domain',[])
    v=a.block('copy',base)
    a.call('copy_input',v['p'],v['w'],a.c(PARAM_START),a.c(NEW_PARAMETERS),a.c(PARAMETERS),typ=None)
    fields=base+[('i','i64')];a.jump('restart',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('restart',fields)
    value=a.select(a.cmp('lt',v['i'],a.c(STATE_WORDS)),a.c(Q//2),a.c(0))
    a.store(v['w'],a.add(a.c(NEW_STATE),v['i']),value);v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(STATE_WORDS+ELIGIBILITY)),'restart',
             [v[k] for k,_ in fields],'evaluate',[v[k] for k,_ in base])
    v=a.block('evaluate',base)
    owner=a.op('buffer','buffer.new',a.c(WORK_WORDS*8,'usize'));post=a.op('mutbuf','borrow.mut',owner)
    status=a.call('compute',v['p'],post,v['n'],typ='u32')
    status=a.call('update_loss',v['p'],post,v['w'],v['n'],v['rate'],status,typ='u32')
    a.op(None,'loan.end',post);a.op(None,'owner.drop',owner);a.ret(status)
    a.block('bad_domain',[]);a.ret(a.c(4,'u32'))
    v=a.block('failed',[('status','u32')]);a.end(v['status'])
