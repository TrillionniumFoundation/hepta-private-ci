"""Exact two-limb Q80 mean-square/root path; all arithmetic executes in HIA."""
from profile import D, Q, EPS80

BASE = 1 << 60
HALF = 1 << 30


def square_parts(a,x):
    x=a.abs(x);hi=a.div(x,a.c(HALF));lo=a.mod(x,a.c(HALF))
    cross=a.mul(a.c(2),a.mul(hi,lo))
    low=a.add(a.mul(lo,lo),a.mul(a.mod(cross,a.c(HALF)),a.c(HALF)))
    high=a.add(a.add(a.mul(hi,hi),a.div(cross,a.c(HALF))),a.div(low,a.c(BASE)))
    return high,a.mod(low,a.c(BASE))


def wide_math(a):
    for name,index in (('wide_square_hi',0),('wide_square_lo',1)):
        v=a.function(name,[('x','i64')],effects='trap')
        parts=square_parts(a,v['x']);a.end(parts[index])
    v=a.function('wide_root',[('hi','i64'),('lo','i64')],effects='trap')
    fields=[(k,'i64') for k in ('hi','lo','lower','upper')]
    a.jump('search',[v['hi'],v['lo'],a.c(0),a.c(16*Q)])
    v=a.block('search',fields)
    mid=a.div(a.add(a.add(v['lower'],v['upper']),a.c(1)),a.c(2))
    hi,lo=square_parts(a,mid)
    # Compare D * mid**2 to the exact accumulated Q80 numerator.
    hi=a.add(a.mul(hi,a.c(D)),a.div(lo,a.c(BASE//D)))
    lo=a.mul(a.mod(lo,a.c(BASE//D)),a.c(D))
    yes=a.op('bool','bool.or',a.cmp('lt',hi,v['hi']),a.all([a.cmp('eq',hi,v['hi']),a.cmp('le',lo,v['lo'])]))
    lower=a.select(yes,mid,v['lower']);upper=a.select(yes,v['upper'],a.sub(mid,a.c(1)))
    a.branch(a.cmp('lt',lower,upper),'search',[v['hi'],v['lo'],lower,upper],'done',[lower])
    v=a.block('done',[('root','i64')]);a.end(v['root'])


def normalize_exact(a):
    base=[('w','mutbuf'),('xp','i64'),('yp','i64')]
    fields=base+[(k,'i64') for k in ('i','hi','lo')]
    v=a.function('normalize',base,result='u32')
    initial=D*EPS80
    a.jump('sum',[v[k] for k,_ in base]+[a.c(0),a.c(initial//BASE),a.c(initial%BASE)])
    v=a.block('sum',fields);x=a.load(v['w'],a.add(v['xp'],v['i']))
    a.branch(a.cmp('le',a.abs(x),a.c(8*Q)),'square',[v[k] for k,_ in fields]+[x],'invalid',[])
    v=a.block('square',fields+[('x','i64')]);hi,lo=square_parts(a,v['x'])
    total=a.add(v['lo'],lo)
    v['hi']=a.add(a.add(v['hi'],hi),a.div(total,a.c(BASE)))
    v['lo']=a.mod(total,a.c(BASE));v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(D)),'sum',[v[k] for k,_ in fields],'root',[v[k] for k,_ in base]+[v['hi'],v['lo']])
    v=a.block('root',base+[('hi','i64'),('lo','i64')])
    root=a.call('wide_root',v['hi'],v['lo'])
    fields=base+[('root','i64'),('i','i64')]
    a.jump('divide',[v[k] for k,_ in base]+[root,a.c(0)])
    v=a.block('divide',fields)
    value=a.qd(a.load(v['w'],a.add(v['xp'],v['i'])),v['root'])
    a.store(v['w'],a.add(v['yp'],v['i']),value);v['i']=a.add(v['i'],a.c(1))
    a.branch(a.cmp('lt',v['i'],a.c(D)),'divide',[v[k] for k,_ in fields],'done',[])
    a.block('done',[]);a.ret(a.c(0,'u32'));a.block('invalid',[]);a.end(a.c(2,'u32'))
