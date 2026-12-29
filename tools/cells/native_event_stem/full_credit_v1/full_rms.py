"""Full RMS pullback, with the frozen exact Q80 root and predivide guard."""
from full_contract import *
from low_rms import BASE, square_parts


def emit_rms(a):
    base=[('w','mutbuf')]+[(k,'i64') for k in ('xp','np','up','dest')]
    fields=base+[(k,'i64') for k in ('i','hi','lo','dot')]
    v=a.function('full_rms_backward',base,result='u32')
    initial=D*EPS80
    a.jump('sum',[v[k] for k,_ in base]+[a.c(0),a.c(initial//BASE),a.c(initial%BASE),a.c(0)])
    v=a.block('sum',fields)
    x=a.load(v['w'],a.add(v['xp'],v['i']))
    n=a.load(v['w'],a.add(v['np'],v['i']))
    u=a.load(v['w'],a.add(v['up'],v['i']))
    valid=a.all([a.cmp('le',a.abs(x),a.c(PRIMAL_VECTOR_LIMIT)),
                 a.cmp('le',a.abs(n),a.c(PRIMAL_VECTOR_LIMIT)),
                 a.cmp('le',a.abs(u),a.c(ADJOINT_LIMIT))])
    a.branch(valid,'accumulate',[v[k] for k,_ in fields]+[x,n,u],'invalid',[])
    v=a.block('accumulate',fields+[(k,'i64') for k in ('x','nv','u')])
    hi,lo=square_parts(a,v['x']);total=a.add(v['lo'],lo)
    v['hi']=a.add(a.add(v['hi'],hi),a.div(total,a.c(BASE)))
    v['lo']=a.mod(total,a.c(BASE));v['dot']=a.add(v['dot'],a.qm(v['nv'],v['u']))
    v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(D)),'sum',[v[k] for k,_ in fields],
             'root',[v[k] for k,_ in base]+[v['hi'],v['lo'],v['dot']])
    v=a.block('root',base+[(k,'i64') for k in ('hi','lo','dot')])
    root=a.call('wide_root',v['hi'],v['lo']);mean=a.div(v['dot'],a.c(D))
    inner=base+[(k,'i64') for k in ('root','mean','i')]
    a.branch(a.cmp('gt',root,a.c(0)),'pull',[v[k] for k,_ in base]+[root,mean,a.c(0)],'invalid',[])
    v=a.block('pull',inner)
    u=a.load(v['w'],a.add(v['up'],v['i']))
    n=a.load(v['w'],a.add(v['np'],v['i']))
    numerator=a.sub(u,a.qm(n,v['mean']))
    limit=a.qm(a.c(ADJOINT_LIMIT),v['root'])
    a.branch(a.cmp('le',a.abs(numerator),limit),'divide',[v[k] for k,_ in inner]+[numerator],'invalid',[])
    v=a.block('divide',inner+[('numerator','i64')])
    value=a.add(a.load(v['w'],a.add(v['dest'],v['i'])),a.qd(v['numerator'],v['root']))
    a.branch(a.cmp('le',a.abs(value),a.c(ADJOINT_LIMIT)),'store',[v[k] for k,_ in inner]+[value],'invalid',[])
    v=a.block('store',inner+[('value','i64')])
    a.store(v['w'],a.add(v['dest'],v['i']),v['value']);v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(D)),'pull',[v[k] for k,_ in inner],'done',[])
    a.block('done',[]);a.ret(a.c(0,'u32'));a.block('invalid',[]);a.end(a.c(3,'u32'))
