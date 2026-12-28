"""Continuous local partials, evaluated in native HIA, not rounding derivatives."""
from fractions import Fraction
import math
from contract import Q,D,PARTIAL_BOUND,quantize


def emit_partials(a):
    v=a.function('phi_prime',[('x','i64')],effects='trap')
    r=a.neg(v['x']);value=a.c(quantize(Fraction(16,math.factorial(17))))
    for j in range(14,-1,-1):
        value=a.add(a.c(quantize(Fraction(j+1,math.factorial(j+2)))),a.qm(r,value))
    a.end(a.neg(value))
    fields=[('w','mutbuf')]+[(k,'i64') for k in ('trace','b0','a0','dest')]
    v=a.function('credit_partials',fields,result='u32')
    load=lambda i:a.load(v['w'],a.add(v['trace'],a.c(i*D)))
    q=a.c(Q);c=lambda x:a.c(quantize(x))
    drive,time,dt,call,put,hit,db,g,da=[load(i) for i in (1,2,4,5,6,7,8,9,11)]
    cx=a.sub(c(Fraction(33,40)),drive);positive=a.cmp('ge',cx,a.c(0))
    y=a.select(positive,cx,a.c(0))
    z=a.call('expneg',y);z2=a.qm(z,z);z3=a.qm(z2,z);z4=a.qm(z2,z2)
    ca=a.qm(c(Fraction(469,2474)),a.mul(a.c(3),a.sub(z,z3)))
    cu=a.qm(c(Fraction(2944,11133)),a.mul(a.c(4),a.sub(z,z4)))
    cw=a.qm(c(Fraction(640,3711)),a.sub(a.qm(a.sub(q,a.mul(a.c(4),y)),z4),z))
    call_drive=a.select(positive,a.neg(a.add(a.add(ca,cu),cw)),a.c(0))
    put_drive=a.select(positive,a.qm(a.mul(a.c(9),y),a.call('expneg',a.mul(a.c(3),y))),a.c(0))
    negative_arg=a.select(positive,a.c(0),a.neg(a.mul(a.c(2),cx)))
    hit_drive=a.select(positive,a.qm(a.add(c(Fraction(3,4)),y),z2),
                       a.qm(c(Fraction(3,4)),a.call('expneg',negative_arg)))
    sigmoid=a.call('sigmoid',time)
    dt_time=a.qm(c(Fraction(19,20)),a.qm(sigmoid,a.sub(q,sigmoid)))
    lam=a.add(c(Fraction(1,2)),hit);eq=a.qd(c(Fraction(1,2)),lam)
    steady=a.div(a.add(a.add(a.mul(a.c(3),call),a.mul(a.c(9),put)),a.mul(a.c(4),a.qm(eq,hit))),a.c(16))
    gap=a.qm(a.sub(lam,c(Fraction(3,4))),dt)
    ph=a.call('phi',gap);phip=a.call('phi_prime',gap)
    integral=a.qm(a.qm(dt,db),ph)
    outputs=[]
    for kind in range(2):
        dhit=hit_drive if kind==0 else a.c(0)
        dcall=call_drive if kind==0 else a.c(0)
        dput=put_drive if kind==0 else a.c(0)
        ddt=dt_time if kind==1 else a.c(0)
        deq=a.neg(a.qm(a.qd(eq,lam),dhit))
        ds=a.div(a.add(a.add(a.mul(a.c(3),dcall),a.mul(a.c(9),dput)),
                      a.mul(a.c(4),a.add(a.qm(deq,hit),a.qm(eq,dhit)))),a.c(16))
        ddb=a.neg(a.qm(a.qm(c(Fraction(3,4)),db),ddt))
        dda=a.neg(a.qm(da,a.add(a.qm(dt,dhit),a.qm(lam,ddt))))
        dgap=a.add(a.qm(dt,dhit),a.qm(a.sub(lam,c(Fraction(3,4))),ddt))
        di=a.add(a.qm(a.add(a.qm(db,ddt),a.qm(dt,ddb)),ph),
                 a.qm(a.qm(a.qm(dt,db),phip),dgap))
        dg=a.qm(c(Fraction(3,16)),a.add(a.qm(dhit,integral),a.qm(hit,di)))
        drb=a.sub(a.sub(a.add(a.neg(a.qm(ddb,steady)),a.qm(a.sub(q,db),ds)),a.qm(dg,eq)),a.qm(g,deq))
        dra=a.add(a.neg(a.qm(dda,eq)),a.qm(a.sub(q,da),deq))
        bp=a.add(a.add(a.qm(ddb,v['b0']),a.qm(dg,v['a0'])),drb)
        ap=a.add(a.qm(dda,v['a0']),dra)
        outputs.extend([bp,ap])
    ok=a.all([a.cmp('le',a.abs(x),a.c(PARTIAL_BOUND)) for x in outputs])
    a.branch(ok,'store',[v['w'],v['dest']]+outputs,'invalid',[])
    out_fields=[('w','mutbuf'),('dest','i64')]+[(f'd{i}','i64') for i in range(4)]
    v=a.block('store',out_fields)
    for i in range(4):a.store(v['w'],a.add(v['dest'],a.c(i)),v[f'd{i}'])
    a.ret(a.c(0,'u32'));a.block('invalid',[]);a.end(a.c(3,'u32'))
