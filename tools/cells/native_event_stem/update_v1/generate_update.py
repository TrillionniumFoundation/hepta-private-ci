"""Compose frozen native credit with full matrix update and native loss gate."""
from update_contract import *
from assembly import Assembly
from generate_credit import (primitives,wide_math,channel_scalar,arrays,validation,
    layer,forward,entry,emit_partials,emit_adjoint,emit_credit_event,
    emit_credit_compute,emit_credit_entry)
from update_apply import emit_update_apply
from update_objective import emit_update_objective

def emit_update_entry(a):
    fields=[('w','mutbuf'),('out','mutbuf'),('i','i64')]
    v=a.function('update_publish',[('w','mutbuf'),('out','mutbuf'),('status','u32')],result='')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'copy',
             [v['w'],v['out'],a.c(0)],'done',[])
    v=a.block('copy',fields);a.store(v['out'],v['i'],a.load(v['w'],v['i']))
    v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(UPDATE_OUTPUT_WORDS)),'copy',[v[k] for k,_ in fields],'done',[])
    a.block('done',[]);a.end()
    base=[('p','readbuf'),('out','mutbuf')]
    v=a.function('event_update',base,result='u32',effects='read,write,alloc,trap')
    plen=a.op('usize','buffer.len',v['p']);olen=a.op('usize','buffer.len',v['out'])
    valid=a.all([a.op('bool','compare.ge',plen,a.c(EVENT_START*8,'usize')),
                 a.op('bool','compare.eq',olen,a.c(UPDATE_OUTPUT_WORDS*8,'usize'))])
    a.branch(valid,'header',[v[k] for k,_ in base],'invalid',[])
    v=a.block('header',base);n=a.load(v['p'],a.c(1))
    checks=[a.cmp('ge',n,a.c(1)),a.cmp('le',n,a.c(MAX_EVENTS))]
    for i,value in enumerate((UPDATE_VERSION,None,D,L,INPUT,HEADS,PARAMETERS,40)):
        if value is not None:checks.append(a.cmp('eq',a.load(v['p'],a.c(i)),a.c(value)))
    a.branch(a.all(checks),'extent',[v[k] for k,_ in base]+[n],'invalid',[])
    fields=base+[('n','i64')];v=a.block('extent',fields)
    words=a.add(a.c(EVENT_START+ELIGIBILITY),a.mul(v['n'],a.c(ROW_WORDS+HEADS)))
    needed=a.mul(a.add(words,a.c(1)),a.c(8))
    actual=a.op('i64','int.cast',a.op('usize','buffer.len',v['p']),attrs={'mode':'checked'})
    a.branch(a.cmp('eq',needed,actual),'admission',[v[k] for k,_ in fields]+[words],'invalid',[])
    fields=fields+[('credit_words','i64')];v=a.block('admission',fields)
    rate=a.load(v['p'],v['credit_words'])
    first=a.add(a.c(EVENT_START),a.mul(v['n'],a.c(ROW_WORDS)))
    checks=[a.call('admit',v['p'],v['n'],typ='bool'),
            a.cmp('ge',rate,a.c(0)),a.cmp('le',rate,a.c(Q)),
            a.call('range_valid',v['p'],a.c(STATE_START),a.c(STATE_WORDS),a.c(Q//2),a.c(Q//2),typ='bool'),
            a.call('range_valid',v['p'],first,a.c(ELIGIBILITY),a.c(0),a.c(0),typ='bool'),
            a.call('range_valid',v['p'],a.add(first,a.c(ELIGIBILITY)),a.mul(v['n'],a.c(HEADS)),a.c(-Q),a.c(Q),typ='bool')]
    a.branch(a.all(checks),'run',[v[k] for k,_ in fields]+[rate],'invalid',[])
    v=a.block('run',fields+[('rate','i64')])
    work_owner=a.op('buffer','buffer.new',a.c(UPDATE_WORK_WORDS*8,'usize'))
    work=a.op('mutbuf','borrow.mut',work_owner)
    byte_count=a.c(credit_input_words(MAX_EVENTS)*8,'usize')
    candidate_owner=a.op('buffer','buffer.new',byte_count)
    candidate=a.op('mutbuf','borrow.mut',candidate_owner)
    status=a.call('credit_pipeline',v['p'],work,v['n'],typ='u32')
    a.store(work,a.c(0),a.c(CREDIT_VERSION))
    status=a.call('update_apply',v['p'],work,candidate,v['n'],v['rate'],status,typ='u32')
    a.op(None,'loan.end',candidate)
    readonly=a.op('readbuf','borrow.read',candidate_owner)
    status=a.call('update_candidate_score',readonly,work,v['n'],v['rate'],status,typ='u32')
    a.op(None,'loan.end',readonly)
    a.call('update_publish',work,v['out'],status,typ=None)
    a.op(None,'loan.end',work)
    a.op(None,'owner.drop',candidate_owner);a.op(None,'owner.drop',work_owner);a.ret(status)
    a.block('invalid',[]);a.end(a.c(1,'u32'))

def generate():
    a=Assembly();a.lines[0]='hia-asm.v1 hepta.hia.program.v9 hcsn_last_drive_time_native_update_q40_v1'
    primitives(a);wide_math(a);channel_scalar(a);arrays(a);validation(a)
    layer(a);forward(a);entry(a);emit_partials(a);emit_adjoint(a)
    emit_credit_event(a);emit_credit_compute(a);emit_credit_entry(a)
    emit_update_apply(a);emit_update_objective(a);emit_update_entry(a)
    return '\n'.join(a.lines)+'\n'

if __name__=='__main__':
    from pathlib import Path
    path=Path(__file__).with_name('native_matrix_update_q40.hiaasm')
    path.write_text(generate());print(path)
