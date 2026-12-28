"""Compose the immutable full-forward v2 with full last-layer temporal credit."""
from pathlib import Path
from contract import *
from assembly import Assembly
from primitives import primitives,channel_scalar
from low_rms import wide_math
from array_ops import arrays
from validation import validation
from generate_hia import layer,forward,entry
from credit_derivatives import emit_partials
from credit_adjoint import emit_adjoint
from credit_recurrence import emit_credit_event,emit_credit_compute


def emit_credit_entry(a):
    base=[('p','readbuf'),('w','mutbuf'),('n','i64')]
    v=a.function('credit_pipeline',base,result='u32')
    status=a.call('compute',v['p'],v['w'],v['n'],typ='u32')
    a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'credit',[v[k] for k,_ in base],'invalid',[])
    v=a.block('credit',base);a.ret(a.call('credit_compute',v['p'],v['w'],v['n'],typ='u32'))
    a.block('invalid',[]);a.end(a.c(2,'u32'))
    fields=[('w','mutbuf'),('out','mutbuf'),('i','i64')]
    v=a.function('credit_publish',[('w','mutbuf'),('out','mutbuf'),('status','u32')],result='')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'copy',[v['w'],v['out'],a.c(0)],'done',[])
    v=a.block('copy',fields);a.store(v['out'],v['i'],a.load(v['w'],v['i']));v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(CREDIT_OUTPUT_WORDS)),'copy',[v[k] for k,_ in fields],'done',[])
    a.block('done',[]);a.end()
    base=[('p','readbuf'),('out','mutbuf')]
    v=a.function('event_credit',base,result='u32',effects='read,write,alloc,trap')
    plen=a.op('usize','buffer.len',v['p']);olen=a.op('usize','buffer.len',v['out'])
    valid=a.all([a.op('bool','compare.ge',plen,a.c(EVENT_START*8,'usize')),
                 a.op('bool','compare.eq',olen,a.c(CREDIT_OUTPUT_WORDS*8,'usize'))])
    a.branch(valid,'header',[v[k] for k,_ in base],'invalid',[])
    v=a.block('header',base);n=a.load(v['p'],a.c(1))
    checks=[a.cmp('ge',n,a.c(1)),a.cmp('le',n,a.c(MAX_EVENTS))]
    for i,value in enumerate((CREDIT_VERSION,None,D,L,INPUT,HEADS,PARAMETERS,40)):
        if value is not None:checks.append(a.cmp('eq',a.load(v['p'],a.c(i)),a.c(value)))
    a.branch(a.all(checks),'extent',[v[k] for k,_ in base]+[n],'invalid',[])
    fields=base+[('n','i64')];v=a.block('extent',fields)
    needed=a.mul(a.add(a.c(EVENT_START+ELIGIBILITY),a.mul(v['n'],a.c(ROW_WORDS+HEADS))),a.c(8))
    actual=a.op('i64','int.cast',a.op('usize','buffer.len',v['p']),attrs={'mode':'checked'})
    a.branch(a.cmp('eq',needed,actual),'admission',[v[k] for k,_ in fields],'invalid',[])
    v=a.block('admission',fields)
    first=a.add(a.c(EVENT_START),a.mul(v['n'],a.c(ROW_WORDS)))
    checks=[a.call('admit',v['p'],v['n'],typ='bool'),
            a.call('range_valid',v['p'],first,a.c(ELIGIBILITY),a.c(-ELIG_BOUND),a.c(ELIG_BOUND),typ='bool'),
            a.call('range_valid',v['p'],a.add(first,a.c(ELIGIBILITY)),a.mul(v['n'],a.c(HEADS)),a.c(-Q),a.c(Q),typ='bool')]
    a.branch(a.all(checks),'run',[v[k] for k,_ in fields],'invalid',[])
    v=a.block('run',fields)
    owner=a.op('buffer','buffer.new',a.c(CREDIT_WORK_WORDS*8,'usize'));work=a.op('mutbuf','borrow.mut',owner)
    status=a.call('credit_pipeline',v['p'],work,v['n'],typ='u32')
    a.call('credit_publish',work,v['out'],status,typ=None)
    a.op(None,'loan.end',work);a.op(None,'owner.drop',owner);a.ret(status)
    a.block('invalid',[]);a.end(a.c(1,'u32'))


def generate():
    a=Assembly();a.lines[0]='hia-asm.v1 hepta.hia.program.v9 hcsn_last_drive_time_credit_q40_v1'
    primitives(a);wide_math(a);channel_scalar(a);arrays(a);validation(a);layer(a);forward(a);entry(a)
    emit_partials(a);emit_adjoint(a);emit_credit_event(a);emit_credit_compute(a);emit_credit_entry(a)
    return '\n'.join(a.lines)+'\n'


if __name__=='__main__':
    p=Path(__file__).with_name('last_drive_time_credit_q40.hiaasm');p.write_text(generate());print(p)
