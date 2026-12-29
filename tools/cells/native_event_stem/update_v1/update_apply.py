"""Native full-coordinate AXPY; no caller output is published here."""
from update_contract import *

def emit_update_apply(a):
    base=[('p','readbuf'),('w','mutbuf'),('candidate','mutbuf'),('n','i64'),('rate','i64'),('status','u32')]
    v=a.function('update_apply',base,result='u32')
    a.branch(a.op('bool','compare.eq',v['status'],a.c(0,'u32')),'copy',
             [v[k] for k,_ in base],'failed',[v['status']])
    v=a.block('copy',base)
    count=a.add(a.c(EVENT_START+ELIGIBILITY),a.mul(v['n'],a.c(ROW_WORDS+HEADS)))
    a.call('copy_input',v['p'],v['candidate'],a.c(0),a.c(0),count,typ=None)
    fields=base+[('i','i64'),('changed','i64')]
    a.jump('coordinate',[v[k] for k,_ in base]+[a.c(0),a.c(0)])
    v=a.block('coordinate',fields)
    family=a.div(v['i'],a.c(PER_FAMILY));within=a.mod(v['i'],a.c(PER_FAMILY))
    row=a.div(within,a.c(FEATURES));column=a.mod(within,a.c(FEATURES))
    start=a.select(a.cmp('eq',family,a.c(0)),a.c(layout()[f'layer{L-1}.drive'][0]),
                   a.c(layout()[f'layer{L-1}.time'][0]))
    offset=a.select(a.cmp('eq',column,a.c(D)),a.add(a.c(D*D),row),a.add(a.mul(row,a.c(D)),column))
    at=a.add(start,offset);old=a.load(v['p'],at)
    gradient=a.load(v['w'],a.add(a.c(GRAD_START),v['i']))
    value=a.sub(old,a.qm(v['rate'],gradient))
    a.store(v['candidate'],at,value)
    v['changed']=a.add(v['changed'],a.select(a.cmp('eq',value,old),a.c(0),a.c(1)))
    v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(TRAINABLE)),'coordinate',[v[k] for k,_ in fields],
             'done',[v['w'],v['changed']])
    v=a.block('done',[('w','mutbuf'),('changed','i64')])
    a.store(v['w'],a.c(CHANGED_COORDINATES),v['changed']);a.ret(a.c(0,'u32'))
    v=a.block('failed',[('status','u32')]);a.end(v['status'])
