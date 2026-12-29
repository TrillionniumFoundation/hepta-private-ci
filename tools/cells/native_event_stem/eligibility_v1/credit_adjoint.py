"""Full seven-head and output-matrix adjoint; every operation is native HIA."""
from contract import *


def emit_adjoint(a):
    base=[('p','readbuf'),('w','mutbuf')]+[(k,'i64') for k in ('n','t','trace')]
    v=a.function('credit_adjoint',base,result='u32')
    fields=base+[('h','i64')]
    a.jump('error',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('error',fields)
    hp=a.add(v['trace'],a.add(a.c(D*len(STATIONS)+D),v['h']))
    target=a.add(a.c(EVENT_START+ELIGIBILITY),
                 a.add(a.mul(v['n'],a.c(ROW_WORDS)),a.add(a.mul(v['t'],a.c(HEADS)),v['h'])))
    err=a.sub(a.load(v['w'],hp),a.load(v['p'],target))
    a.branch(a.cmp('le',a.abs(err),a.c(64*Q)),'error_store',[v[k] for k,_ in fields]+[err],'invalid',[])
    v=a.block('error_store',fields+[('err','i64')])
    a.store(v['w'],a.add(a.c(HEAD_ERROR),v['h']),v['err'])
    loss=a.add(a.load(v['w'],a.c(LOSS_AT)),a.div(a.qm(v['err'],v['err']),a.c(2)))
    a.store(v['w'],a.c(LOSS_AT),loss)
    v['h']=a.add(v['h'],a.c(1))
    a.branch(a.cmp('lt',v['h'],a.c(HEADS)),'error',[v[k] for k,_ in fields],'u_start',[v[k] for k,_ in base])
    v=a.block('u_start',base)
    a.jump('u_row',[v[k] for k,_ in base]+[a.c(0)])
    urow=base+[('d','i64')]
    v=a.block('u_row',urow)
    a.jump('u_col',[v[k] for k,_ in urow]+[a.c(0),a.c(0)])
    ufields=urow+[('h','i64'),('sum','i64')]
    v=a.block('u_col',ufields)
    offset=a.add(a.c(layout()['head.PERC'][0]),
                 a.add(a.mul(a.div(v['h'],a.c(4)),a.c(4*D+4)),
                       a.add(a.mul(a.mod(v['h'],a.c(4)),a.c(D)),v['d'])))
    weight=a.load(v['p'],offset);err=a.load(v['w'],a.add(a.c(HEAD_ERROR),v['h']))
    v['sum']=a.add(v['sum'],a.qm(weight,err));v['h']=a.add(v['h'],a.c(1))
    a.branch(a.cmp('lt',v['h'],a.c(HEADS)),'u_col',[v[k] for k,_ in ufields],'u_store',[v[k] for k,_ in urow]+[v['sum']])
    v=a.block('u_store',urow+[('sum','i64')])
    a.store(v['w'],a.add(a.c(HIDDEN_ADJOINT),v['d']),v['sum'])
    v['d']=a.add(v['d'],a.c(1))
    a.branch(a.cmp('lt',v['d'],a.c(D)),'u_row',[v[k] for k,_ in urow],'a_start',[v[k] for k,_ in base])
    v=a.block('a_start',base);a.jump('a_row',[v[k] for k,_ in base]+[a.c(0)])
    arow=base+[('r','i64')];v=a.block('a_row',arow)
    a.jump('a_col',[v[k] for k,_ in arow]+[a.c(0),a.c(0)])
    afields=arow+[('d','i64'),('sum','i64')]
    v=a.block('a_col',afields)
    wp=a.add(a.c(layout()[f'layer{L-1}.out'][0]),a.add(a.mul(v['d'],a.c(D)),v['r']))
    weight=a.load(v['p'],wp);u=a.load(v['w'],a.add(a.c(HIDDEN_ADJOINT),v['d']))
    v['sum']=a.add(v['sum'],a.qm(weight,u));v['d']=a.add(v['d'],a.c(1))
    a.branch(a.cmp('lt',v['d'],a.c(D)),'a_col',[v[k] for k,_ in afields],'a_guard',[v[k] for k,_ in arow]+[v['sum']])
    v=a.block('a_guard',arow+[('sum','i64')])
    gate=a.load(v['w'],a.add(v['trace'],a.add(a.c(16*D),v['r'])))
    value=a.mul(a.c(6),a.qm(gate,a.qm(a.c(quantize(2**-.5)),v['sum'])))
    a.branch(a.cmp('le',a.abs(value),a.c(ADJOINT_BOUND)),'a_store',[v[k] for k,_ in arow]+[value],'invalid',[])
    v=a.block('a_store',arow+[('value','i64')])
    a.store(v['w'],a.add(a.c(ADJOINT),v['r']),v['value'])
    v['r']=a.add(v['r'],a.c(1))
    a.branch(a.cmp('lt',v['r'],a.c(D)),'a_row',[v[k] for k,_ in arow],'done',[])
    a.block('done',[]);a.ret(a.c(0,'u32'));a.block('invalid',[]);a.end(a.c(3,'u32'))
