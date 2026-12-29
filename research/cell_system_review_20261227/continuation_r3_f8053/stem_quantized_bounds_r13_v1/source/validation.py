"""Native admission precedes allocation or any caller output store."""
from profile import *


def validation(a):
    base=[('p','readbuf')]+[(k,'i64') for k in ('start','count','lo','hi')]
    fields=base+[('i','i64')];v=a.function('range_valid',base,result='bool',effects='read,trap')
    a.jump('loop',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('loop',fields);x=a.load(v['p'],a.add(v['start'],v['i']))
    ok=a.all([a.cmp('ge',x,v['lo']),a.cmp('le',x,v['hi'])])
    a.branch(ok,'next',[v[k] for k,_ in fields],'invalid',[])
    v=a.block('next',fields);v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],v['count']),'loop',[v[k] for k,_ in fields],'done',[])
    a.block('done',[]);a.ret(a.c(True,'bool'));a.block('invalid',[]);a.end(a.c(False,'bool'))
    base=[('p','readbuf')]+[(k,'i64') for k in ('wp','rows','cols','cap','biascap')]
    fields=base+[(k,'i64') for k in ('row','col','sum')]
    v=a.function('matrix_valid',base,result='bool',effects='read,trap')
    a.jump('row',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('row',base+[('row','i64')]); b=a.load(v['p'],a.add(v['wp'],a.add(a.mul(v['rows'],v['cols']),v['row'])))
    a.branch(a.cmp('le',a.abs(b),v['biascap']),'sum',[v[k] for k,_ in base]+[v['row'],a.c(0),a.c(0)],'invalid',[])
    v=a.block('sum',fields);x=a.load(v['p'],a.add(v['wp'],a.add(a.mul(v['row'],v['cols']),v['col'])))
    v['sum']=a.add(v['sum'],a.abs(x));v['col']=a.add(v['col'],a.c(1))
    a.branch(a.cmp('lt',v['col'],v['cols']),'sum',[v[k] for k,_ in fields],'endrow',[v[k] for k,_ in fields])
    v=a.block('endrow',fields)
    a.branch(a.cmp('le',v['sum'],v['cap']),'next',[v[k] for k,_ in base]+[v['row']],'invalid',[])
    v=a.block('next',base+[('row','i64')]);v['row']=a.add(v['row'],a.c(1))
    a.branch(a.cmp('lt',v['row'],v['rows']),'row',[v[k] for k,_ in base]+[v['row']],'done',[])
    a.block('done',[]);a.ret(a.c(True,'bool'));a.block('invalid',[]);a.end(a.c(False,'bool'))
    base=[('p','readbuf'),('n','i64')];v=a.function('admit',base,result='bool',effects='read,trap')
    checks=[a.call('range_valid',v['p'],a.c(PARAM_START),a.c(PARAMETERS),a.c(-8*Q),a.c(8*Q),typ='bool'),
            a.call('range_valid',v['p'],a.c(STATE_START),a.c(STATE_WORDS),a.c(0),a.c(Q),typ='bool')]
    a.branch(a.all(checks),'matrices',[v[k] for k,_ in base],'invalid',[])
    v=a.block('matrices',base); checks=[]
    for name,(offset,rows,cols) in layout().items():
        if name.endswith('.bias'):continue
        kind=name.split('.')[-1]
        cap,bias=(6,0) if name=='input' else ((7,0) if name.startswith('head.') else {'drive':(2.1,.251),'time':(1.1,4),'gate':(1.1,2.501),'out':(.009,0)}[kind])
        checks.append(a.call('matrix_valid',v['p'],a.c(offset),a.c(rows),a.c(cols),a.c(quantize(cap)),a.c(quantize(bias)),typ='bool'))
    a.branch(a.all(checks),'row',[v[k] for k,_ in base]+[a.c(0)],'invalid',[])
    fields=base+[('i','i64')];v=a.block('row',fields);at=a.add(a.c(EVENT_START),a.mul(v['i'],a.c(ROW_WORDS)))
    reset=a.load(v['p'],at)
    checks=[a.cmp('ge',reset,a.c(0)),a.cmp('le',reset,a.c(1)),a.call('range_valid',v['p'],a.add(at,a.c(1)),a.c(INPUT),a.c(-Q),a.c(Q),typ='bool')]
    a.branch(a.all(checks),'next',[v[k] for k,_ in fields],'invalid',[])
    v=a.block('next',fields);v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],v['n']),'row',[v[k] for k,_ in fields],'done',[])
    a.block('done',[]);a.ret(a.c(True,'bool'));a.block('invalid',[]);a.end(a.c(False,'bool'))
