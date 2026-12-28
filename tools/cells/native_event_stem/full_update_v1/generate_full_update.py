"""Compose unchanged full reverse with constrained update and atomic output."""
from pathlib import Path
import sys
from full_update_contract import *
from assembly import Assembly
from generate_full import primitives,wide_math,channel_scalar,arrays,validation,layer,forward,emit_affine,emit_heads,emit_pipeline
from full_rms import emit_rms
from full_reverse import emit_reverse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'eligibility_v1'))
from credit_derivatives import emit_partials
from full_update_apply import emit_update_apply
from full_update_score import emit_update_score

def emit_update_entry(a):
    base=[('p','readbuf'),('out','mutbuf')]
    v=a.function('event_full_update',base,result='u32',effects='read,write,alloc,trap')
    plen=a.op('usize','buffer.len',v['p']);olen=a.op('usize','buffer.len',v['out'])
    valid=a.all([a.op('bool','compare.ge',plen,a.c(EVENT_START*8,'usize')),
                 a.op('bool','compare.eq',olen,a.c(FULL_UPDATE_OUTPUT_WORDS*8,'usize'))])
    a.branch(valid,'header',[v[k] for k,_ in base],'invalid',[])
    v=a.block('header',base);n=a.load(v['p'],a.c(1))
    checks=[a.cmp('ge',n,a.c(1)),a.cmp('le',n,a.c(MAX_EVENTS))]
    for i,value in enumerate((FULL_UPDATE_VERSION,None,D,L,INPUT,HEADS,PARAMETERS,40)):
        if value is not None:checks.append(a.cmp('eq',a.load(v['p'],a.c(i)),a.c(value)))
    fields=base+[('n','i64')]
    a.branch(a.all(checks),'extent',[v[k] for k,_ in base]+[n],'invalid',[])
    v=a.block('extent',fields)
    words=a.add(a.c(EVENT_START),a.mul(v['n'],a.c(ROW_WORDS+HEADS)))
    needed=a.mul(a.add(words,a.c(1)),a.c(8))
    actual=a.op('i64','int.cast',a.op('usize','buffer.len',v['p']),attrs={'mode':'checked'})
    a.branch(a.cmp('eq',needed,actual),'admission',[v[k] for k,_ in fields]+[words],'invalid',[])
    fields=fields+[('credit_words','i64')];v=a.block('admission',fields)
    rate=a.load(v['p'],v['credit_words']);targets=a.add(a.c(EVENT_START),a.mul(v['n'],a.c(ROW_WORDS)))
    checks=[a.call('admit',v['p'],v['n'],typ='bool'),a.cmp('ge',rate,a.c(0)),a.cmp('le',rate,a.c(Q)),
      a.call('range_valid',v['p'],targets,a.mul(v['n'],a.c(HEADS)),a.c(-Q),a.c(Q),typ='bool')]
    a.branch(a.all(checks),'run',[v[k] for k,_ in fields]+[rate],'invalid',[])
    v=a.block('run',fields+[('rate','i64')])
    before_owner=a.op('buffer','buffer.new',a.c(FULL_WORK_WORDS*8,'usize'))
    before=a.op('mutbuf','borrow.mut',before_owner)
    candidate_owner=a.op('buffer','buffer.new',a.c(full_input_words(MAX_EVENTS)*8,'usize'))
    candidate=a.op('mutbuf','borrow.mut',candidate_owner)
    status=a.call('full_pipeline',v['p'],before,v['n'],typ='u32')
    a.store(before,a.c(0),a.c(FULL_VERSION))
    status=a.call('full_update_apply',v['p'],before,candidate,v['n'],v['rate'],status,typ='u32')
    a.op(None,'loan.end',candidate)
    readonly=a.op('readbuf','borrow.read',candidate_owner)
    status=a.call('full_update_score',readonly,before,v['out'],v['n'],v['rate'],status,typ='u32')
    a.op(None,'loan.end',readonly);a.op(None,'loan.end',before)
    a.op(None,'owner.drop',candidate_owner);a.op(None,'owner.drop',before_owner);a.ret(status)
    a.block('invalid',[]);a.end(a.c(1,'u32'))

def generate():
    a=Assembly();a.lines[0]='hia-asm.v1 hepta.hia.program.v9 hcsn_all_admissible_native_update_q40_v1'
    primitives(a);wide_math(a);channel_scalar(a);arrays(a);validation(a);layer(a);forward(a)
    emit_affine(a);emit_heads(a);emit_partials(a);emit_rms(a);emit_reverse(a);emit_pipeline(a,'all')
    emit_update_apply(a);emit_update_score(a);emit_update_entry(a)
    return '\n'.join(a.lines)+'\n'
