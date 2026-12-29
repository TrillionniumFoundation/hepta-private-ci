"""Generate the complete same-architecture Q40 smoke forward, no host numerics."""
from pathlib import Path
from assembly import Assembly
from primitives import primitives, channel_scalar
from array_ops import arrays
from low_rms import wide_math
from validation import validation
from profile import *

X = OUTPUT_WORDS
STATE = X + D


def layer(a):
    base=[('p','readbuf'),('w','mutbuf')]+[(k,'i64') for k in ('param','trace','state')]
    v=a.function('layer',base,result='u32')
    status=a.call('normalize',v['w'],a.c(X),v['trace'],typ='u32')
    a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'project',[v[k] for k,_ in base],'invalid',[])
    v=a.block('project',base)
    for i in range(3):
        a.call('matvec',v['p'],v['w'],a.add(v['param'],a.c(i*(D*D+D))),v['trace'],a.add(v['trace'],a.c((i+1)*D)),a.c(D),a.c(D),a.c(0),typ=None)
    fields=base+[('i','i64')];a.jump('scalar',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('scalar',fields);at=a.add(v['trace'],v['i']);st=a.add(v['state'],v['i'])
    values=[a.load(v['w'],a.add(at,a.c(k*D))) for k in (1,2,3)]
    values += [a.load(v['w'],st),a.load(v['w'],a.add(st,a.c(D)))]
    a.call('scalar',v['w'],at,*values,typ=None)
    a.store(v['w'],st,a.load(v['w'],a.add(at,a.c(13*D))))
    a.store(v['w'],a.add(st,a.c(D)),a.load(v['w'],a.add(at,a.c(14*D))))
    v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(D)),'scalar',[v[k] for k,_ in fields],'out',[v[k] for k,_ in base])
    v=a.block('out',base)
    a.call('matvec',v['p'],v['w'],a.add(v['param'],a.c(3*(D*D+D))),a.add(v['trace'],a.c(17*D)),a.add(v['trace'],a.c(18*D)),a.c(D),a.c(D),a.c(0),typ=None)
    a.jump('residual',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('residual',fields); x=a.load(v['w'],a.add(a.c(X),v['i']))
    out=a.load(v['w'],a.add(v['trace'],a.add(a.c(18*D),v['i'])))
    val=a.add(x,a.qm(a.c(quantize(2**-.5)),out))
    a.store(v['w'],a.add(a.c(X),v['i']),val)
    a.store(v['w'],a.add(v['trace'],a.add(a.c(19*D),v['i'])),val)
    v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(D)),'residual',[v[k] for k,_ in fields],'done',[])
    a.block('done',[]);a.ret(a.c(0,'u32'));a.block('invalid',[]);a.end(a.c(2,'u32'))


def forward(a):
    base=[('p','readbuf'),('w','mutbuf'),('n','i64')];v=a.function('compute',base,result='u32')
    a.call('copy_input',v['p'],v['w'],a.c(0),a.c(0),a.c(HEADER_WORDS),typ=None)
    a.call('copy_input',v['p'],v['w'],a.c(STATE_START),a.c(STATE),a.c(STATE_WORDS),typ=None)
    fields=base+[('t','i64')];a.jump('event',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('event',fields);at=a.add(a.c(EVENT_START),a.mul(v['t'],a.c(ROW_WORDS)))
    a.branch(a.cmp('eq',a.load(v['p'],at),a.c(1)),'reset',[v[k] for k,_ in fields]+[a.c(0)],'embed',[v[k] for k,_ in fields])
    v=a.block('reset',fields+[('i','i64')]);a.store(v['w'],a.add(a.c(STATE),v['i']),a.c(Q//2));v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(STATE_WORDS)),'reset',[v[k] for k,_ in fields]+[v['i']],'embed',[v[k] for k,_ in fields])
    v=a.block('embed',fields);at=a.add(a.c(EVENT_START+1),a.mul(v['t'],a.c(ROW_WORDS)))
    a.call('matvec',v['p'],v['w'],a.c(PARAM_START),at,a.c(X),a.c(D),a.c(INPUT),a.c(1),typ=None)
    for l in range(L):
        if l:v=a.block(f'layer{l}',fields)
        tp=a.add(a.c(HEADER_WORDS+l*D*len(STATIONS)),a.mul(v['t'],a.c(TRACE_WORDS)))
        status=a.call('layer',v['p'],v['w'],a.c(layout()[f'layer{l}.drive'][0]),tp,a.c(STATE+2*D*l),typ='u32')
        a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),f'layer{l+1}' if l<L-1 else 'heads',[v[k] for k,_ in fields],'invalid',[])
    v=a.block('heads',fields);hp=a.add(a.c(HEADER_WORDS+L*D*len(STATIONS)),a.mul(v['t'],a.c(TRACE_WORDS)))
    a.call('copy_work',v['w'],a.c(X),hp,a.c(D),typ=None)
    for i,family in enumerate(FAMILIES):
        a.call('matvec',v['p'],v['w'],a.c(layout()['head.'+family][0]),a.c(X),a.add(hp,a.c(D+4*i)),a.c(4),a.c(D),a.c(0),typ=None)
    v['t']=a.add(v['t'],a.c(1))
    a.branch(a.cmp('lt',v['t'],v['n']),'event',[v[k] for k,_ in fields],'done',[v['w']])
    v=a.block('done',[('w','mutbuf')]);a.call('copy_work',v['w'],a.c(STATE),a.c(OUTPUT_WORDS-STATE_WORDS),a.c(STATE_WORDS),typ=None)
    a.ret(a.c(0,'u32'));a.block('invalid',[]);a.end(a.c(2,'u32'))


def entry(a):
    base=[('p','readbuf'),('out','mutbuf')];v=a.function('event_forward',base,result='u32',effects='read,write,alloc,trap')
    plen=a.op('usize','buffer.len',v['p']);olen=a.op('usize','buffer.len',v['out'])
    checks=[a.op('bool','compare.ge',plen,a.c(EVENT_START*8,'usize')),a.op('bool','compare.eq',olen,a.c(OUTPUT_WORDS*8,'usize'))]
    a.branch(a.all(checks),'header',[v[k] for k,_ in base],'invalid',[])
    v=a.block('header',base);n=a.load(v['p'],a.c(1))
    checks=[a.cmp('ge',n,a.c(1)),a.cmp('le',n,a.c(MAX_EVENTS))]
    for i,value in enumerate((VERSION,None,D,L,INPUT,HEADS,PARAMETERS,40)):
        if value is not None:checks.append(a.cmp('eq',a.load(v['p'],a.c(i)),a.c(value)))
    a.branch(a.all(checks),'extent',[v[k] for k,_ in base]+[n],'invalid',[])
    fields=base+[('n','i64')];v=a.block('extent',fields)
    needed=a.mul(a.add(a.c(EVENT_START),a.mul(v['n'],a.c(ROW_WORDS))),a.c(8))
    plen=a.op('i64','int.cast',a.op('usize','buffer.len',v['p']),attrs={'mode':'checked'})
    a.branch(a.cmp('eq',plen,needed),'admission',[v[k] for k,_ in fields],'invalid',[])
    v=a.block('admission',fields);ok=a.call('admit',v['p'],v['n'],typ='bool')
    a.branch(ok,'run',[v[k] for k,_ in fields],'invalid',[])
    v=a.block('run',fields);owner=a.op('buffer','buffer.new',a.c(WORK_WORDS*8,'usize'))
    work=a.op('mutbuf','borrow.mut',owner)
    status=a.call('compute',v['p'],work,v['n'],typ='u32')
    a.call('publish',work,v['out'],status,typ=None)
    a.op(None,'loan.end',work);a.op(None,'owner.drop',owner);a.ret(status)
    a.block('invalid',[]);a.end(a.c(1,'u32'))


def generate():
    a=Assembly();primitives(a);wide_math(a);channel_scalar(a);arrays(a);validation(a);layer(a);forward(a);entry(a)
    return '\n'.join(a.lines)+'\n'


if __name__=='__main__':
    p=Path(__file__).with_name('event_stem_q40.hiaasm');p.write_text(generate());print(p)
