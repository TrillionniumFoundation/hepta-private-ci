"""All seven native head gradients and the hidden cotangent."""
from full_contract import *

def emit_heads(a):
    base=[('p','readbuf'),('w','mutbuf'),('n','i64'),('t','i64')]
    fields=base+[('h','i64')]
    v=a.function('full_heads',base,result='u32')
    a.jump('error',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('error',fields)
    hp=a.add(a.c(HEADER_WORDS+L*D*len(STATIONS)+D),a.add(a.mul(v['t'],a.c(TRACE_WORDS)),v['h']))
    target=a.add(a.c(EVENT_START),a.add(a.mul(v['n'],a.c(ROW_WORDS)),a.add(a.mul(v['t'],a.c(HEADS)),v['h'])))
    error=a.sub(a.load(v['w'],hp),a.load(v['p'],target))
    a.branch(a.cmp('le',a.abs(error),a.c(HEAD_ERROR_LIMIT)),'error_store',[v[k] for k,_ in fields]+[error],'invalid',[])
    v=a.block('error_store',fields+[('error','i64')])
    a.store(v['w'],a.add(a.c(FULL_HEAD_ERROR),v['h']),v['error'])
    loss=a.add(a.load(v['w'],a.c(FULL_LOSS_AT)),a.div(a.qm(v['error'],v['error']),a.c(2)))
    a.store(v['w'],a.c(FULL_LOSS_AT),loss);v['h']=a.add(v['h'],a.c(1))
    a.branch(a.cmp('lt',v['h'],a.c(HEADS)),'error',[v[k] for k,_ in fields],'project0',[v[k] for k,_ in base])
    for index,family in enumerate(FAMILIES):
        v=a.block('project'+str(index),base)
        if index==0:a.call('full_zero',v['w'],a.c(DY),a.c(D),typ=None)
        xp=a.add(a.c(HEADER_WORDS+L*D*len(STATIONS)),a.mul(v['t'],a.c(TRACE_WORDS)))
        status=a.call('full_affine_backward',v['p'],v['w'],a.c(layout()['head.'+family][0]),xp,
            a.c(FULL_HEAD_ERROR+4*index),a.c(DY),a.c(4),a.c(D),a.c(0),typ='u32')
        last=index==len(FAMILIES)-1
        a.branch(a.op('bool','compare.eq',status,a.c(0,'u32')),'done' if last else 'project'+str(index+1),
                 [] if last else [v[k] for k,_ in base],'invalid',[])
    a.block('done',[]);a.ret(a.c(0,'u32'));a.block('invalid',[]);a.end(a.c(3,'u32'))
