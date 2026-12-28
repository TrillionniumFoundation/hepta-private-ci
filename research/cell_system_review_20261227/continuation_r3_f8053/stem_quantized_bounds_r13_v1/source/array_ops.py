"""Bounded matrix, vector and byte-transport HIA functions."""
from profile import D, Q, OUTPUT_WORDS


def arrays(a):
    for name,source_type in (('copy_input','readbuf'),('copy_work','mutbuf')):
        fields=[('src',source_type),('dst','mutbuf')]+[(k,'i64') for k in ('from','to','count','i')]
        # copy_work uses one mutable capability, so cannot alias it as two args.
        if name=='copy_work':fields=[('dst','mutbuf')]+[(k,'i64') for k in ('from','to','count','i')]
        base=fields[:-1];v=a.function(name,base,result='')
        a.jump('loop',[v[k] for k,_ in base]+[a.c(0)])
        v=a.block('loop',fields)
        src=v.get('src',v['dst']); x=a.load(src,a.add(v['from'],v['i']))
        a.store(v['dst'],a.add(v['to'],v['i']),x)
        v['i']=a.add(v['i'],a.c(1))
        a.branch(a.cmp('lt',v['i'],v['count']),'loop',[v[k] for k,_ in fields],'done',[])
        a.block('done',[]);a.end()
    base=[('p','readbuf'),('w','mutbuf')]+[(k,'i64') for k in ('wp','xp','yp','rows','cols','external')]
    fields=base+[(k,'i64') for k in ('row','col','sum')]
    v=a.function('matvec',base,result='');a.jump('row',[v[k] for k,_ in base]+[a.c(0)])
    v=a.block('row',base+[('row','i64')]); bp=a.add(a.add(v['wp'],a.mul(v['rows'],v['cols'])),v['row'])
    a.jump('dot',[v[k] for k,_ in base]+[v['row'],a.c(0),a.load(v['p'],bp)])
    v=a.block('dot',fields)
    a.branch(a.cmp('eq',v['external'],a.c(1)),'input',[v[k] for k,_ in fields],'work',[v[k] for k,_ in fields])
    for name,buf in (('input','p'),('work','w')):
        v=a.block(name,fields); x=a.load(v[buf],a.add(v['xp'],v['col']))
        a.jump('accumulate',[v[k] for k,_ in fields]+[x])
    v=a.block('accumulate',fields+[('x','i64')])
    at=a.add(v['wp'],a.add(a.mul(v['row'],v['cols']),v['col']))
    v['sum']=a.add(v['sum'],a.qm(a.load(v['p'],at),v['x']));v['col']=a.add(v['col'],a.c(1))
    a.branch(a.cmp('lt',v['col'],v['cols']),'dot',[v[k] for k,_ in fields],'store',[v[k] for k,_ in fields])
    v=a.block('store',fields);a.store(v['w'],a.add(v['yp'],v['row']),v['sum'])
    v['row']=a.add(v['row'],a.c(1))
    a.branch(a.cmp('lt',v['row'],v['rows']),'row',[v[k] for k,_ in base]+[v['row']],'done',[])
    a.block('done',[]);a.end()
    from low_rms import normalize_exact
    normalize_exact(a)
    base=[('w','mutbuf'),('out','mutbuf'),('status','u32')]
    v=a.function('publish',base,result='')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'copy',[v['w'],v['out'],a.c(0)],'done',[])
    fields=[('w','mutbuf'),('out','mutbuf'),('i','i64')];v=a.block('copy',fields)
    a.store(v['out'],v['i'],a.load(v['w'],v['i']));v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(OUTPUT_WORDS)),'copy',[v[k] for k,_ in fields],'done',[])
    a.block('done',[]);a.end()
