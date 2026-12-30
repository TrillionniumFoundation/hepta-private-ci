"""Emit HIA v9 integer address readout and exact minimum-cost constrained weight editor."""
from pathlib import Path
N=4096
C=32768
A=1<<20
SHIFT=A+13*C
INF=1<<48
WORDS=32+2*N
LIMITS=('temporal','edit12')
def start():
    global serial,lines
    serial=0
    lines=['hia-asm.v1 hepta.hia.program.v9 hepta_temporal_editor']
def emit(s):lines.append(s)
def block(s):
    global constants
    constants={}
    emit('block '+s)
def temp():
    global serial
    serial+=1
    return 'z'+str(serial)
def const(a,kind='u64'):
    if isinstance(a,str):return a
    assert type(a)==int and a>=0
    if (a,kind) not in constants:
        key=temp()
        emit('  '+key+':'+kind+' = const() {"value":'+str(a)+'}')
        constants[a,kind]=key
    return constants[a,kind]
def o(op,*args,kind='u64',attr=''):
    name=temp()+':'+kind if kind else '_'
    vals=','.join(const(x) for x in args)
    emit('  '+name+' = '+op+'('+vals+')'+attr)
    return name.split(':')[0]
def add(a,b):return o('int.add.wrap',a,b)
def sub(a,b):return o('int.sub.wrap',a,b)
def mul(a,b):return o('int.mul.wrap',a,b)
def div(a,b):return o('int.div.checked',a,b)
def rem(a,b):return o('int.rem.checked',a,b)
def shl(a,b):return o('int.shl.checked',a,b)
def shr(a,b):return o('int.shr.checked',a,b)
def band(a,b):return o('bit.and',a,b)
def bor(a,b):return o('bit.or',a,b)
def xor(a,b):return o('bit.xor',a,b)
def cmp(op,a,b):return o('compare.'+op,a,b,kind='bool')
def eq(a,b):return cmp('eq',a,b)
def gt(a,b):return cmp('gt',a,b)
def ge(a,b):return cmp('ge',a,b)
def lt(a,b):return cmp('lt',a,b)
def both(a,b):return o('bool.and',a,b,kind='bool')
def sel(c,a,b):return o('select',c,a,b)
def ind(c):return sel(c,1,0)


def inv(v):return sub(65536,v)
def pos(a):return const(a,'usize')if type(a)is int else o('int.cast',a,kind='usize',attr=' {"mode":"wrap"}')
def count(buf):return o('int.cast',o('buffer.len',buf,kind='usize'),attr=' {"mode":"wrap"}')
def offset(index):return pos(8*index if type(index)is int else mul(index,8))
def get(buf,index):return o('buffer.load.u64.le',buf,offset(index))
def put(buf,index,value):o('buffer.store.u64.le',buf,offset(index),value,kind=None)
def checkword(w):return both(gt(w,0),lt(w,65536))
def atbit(x,j):return gt(band(x,1<<j),0)
def lowest(x,y):return sel(lt(x,y),x,y)
def plus(*vals):
    v=vals[0]
    for x in vals[1:]:v=add(v,x)
    return v
def ret(v):
    emit('  ret('+const(v,'u32')+')')
def goto(name,*xs):
    return name+'('+','.join(const(x)for x in xs)+')'
def branch(ok,yes,no='bad()'):
    emit('  branch '+ok+' '+yes+' '+no)
def jump(yes):emit('  jump '+yes)
def fn(name):
    emit('fn '+name+'(src:readbuf,dst:mutbuf) -> (u32) effects(read,write,trap) entry(size)')
    block('size(src:readbuf,dst:mutbuf)')
    return count('src'),count('dst')
def end():
    block('bad()');ret(1)
    block('done()');ret(0)
    emit('end')
def score(buf,x,step):
    total=get(buf,0)
    bipolar=eq(get(buf,37 if step==3 else 13),1)
    for j in range(12):
        v=get(buf,1+step*j)
        total=add(total,sel(atbit(x,j),v,sel(bipolar,inv(v),C)))
    return total
def readout():
    n,m=fn('temporal')
    ok=both(both(gt(m,0),eq(band(m,7),0)),eq(n,add(m,15*8)))
    branch(ok,goto('check','src','dst',shr(m,3)))
    block('check(a:readbuf,b:mutbuf,n:u64)')
    ok=checkword(get('a',0))
    for j in range(12):ok=both(ok,checkword(get('a',j+1)))
    x=get('a',14)
    ok=both(ok,lt(get('a',13),2))
    branch(both(ok,lt(x,64)),goto('step','a','b','n',0,x))
    block('step(s:readbuf,d:mutbuf,total:u64,i:u64,previous:u64)')
    y=get('s',add(15,'i'))
    branch(lt(y,64),goto('write','s','d','total','i','previous',y))
    block('write(p:readbuf,q:mutbuf,nq:u64,idx:u64,a0:u64,a1:u64)')
    x=add('a0',mul('a1',64))
    value=score('p',x,1)
    put('q','idx',add(shl(value,12),x))
    nxt=add('idx',1)
    branch(lt(nxt,'nq'),goto('step','p','q','nq',nxt,'a1'),'done()')
    end()
def edit():
    n,m=fn('edit12')
    branch(both(eq(m,8*WORDS),eq(n,8*(38+N))),goto('header','src','dst'))
    block('header(a:readbuf,b:mutbuf)')
    ok=checkword(get('a',0))
    ok=both(ok,lt(get('a',37),2))
    for j in range(12):
        old,val,price=[get('a',i+3*j)for i in (1,2,3)]
        ok=both(ok,both(checkword(old),checkword(val)))
        ok=both(ok,checkword(price))
    branch(ok,goto('seed','a','b',0,0))
    block('seed(s:readbuf,d:mutbuf,x:u64,used:u64)')
    rule=get('s',add('x',38))
    mode=shr(rule,20)
    margin=band(rule,A-1)
    idle=eq(rule,0)
    active=both(gt(mode,0),both(lt(mode,4),gt(margin,0)))
    old=score('s','x',3)
    protect=eq(mode,1)
    ok=both(o('bool.or',idle,active,kind='bool'),
            o('bool.or',cmp('ne',mode,1),cmp('ne',old,13*C),kind='bool'))
    positive=o('bool.or',eq(mode,2),both(protect,gt(old,13*C)),kind='bool')
    negative=o('bool.or',eq(mode,3),both(protect,lt(old,13*C)),kind='bool')
    entry=add(shl(sub(A,margin),12),'x')
    i=add(32,mul(2,'x'))
    put('d',i,sel(positive,entry,INF))
    put('d',add(i,1),sel(negative,entry,INF))
    k=add('used',ind(active))
    branch(ok,goto('seednext','s','d',add('x',1),k))
    block('seednext(sr:readbuf,dr:mutbuf,nx:u64,nr:u64)')
    branch(lt('nx',N),goto('seed','sr','dr','nx','nr'),goto('prepare','sr','dr','nr'))
    block('prepare(sp:readbuf,dp:mutbuf,count:u64)')
    put('dp',7,'count')
    branch(gt('count',0),goto('mix','sp','dp',0,1,0))
    # Pair i and i+stride. Lower j bits of i are already choice-mask bits.
    block('mix(u:readbuf,v:mutbuf,j:u64,stride:u64,pair:u64)')
    lo=band('pair',sub('stride',1))
    idx=sub(mul('pair',2),lo)
    p0=add(32,mul(2,idx))
    p1=add(p0,mul(2,'stride'))
    x0=get('v',p0);x1=get('v',p1)
    y0=get('v',add(p0,1));y1=get('v',add(p1,1))
    bipolar=eq(get('u',37),1)
    for t,at in enumerate((p0,p1)):
        e=get('u',add(1+t,mul(3,'j')))
        ep=shl(e,12)
        em=shl(inv(e),12)
        put('v',at,lowest(add(x0,sel(bipolar,em,C<<12)),add(x1,ep)))
        put('v',add(at,1),lowest(add(y0,sel(bipolar,ep,C<<12)),add(y1,em)))
    k=add('pair',1)
    branch(lt(k,N//2),goto('mix','u','v','j','stride',k),goto('stage','u','v',add('j',1),mul('stride',2)))
    block('stage(os:readbuf,od:mutbuf,stageid:u64,width:u64)')
    branch(lt('stageid',12),goto('mix','os','od','stageid','width',0),
           goto('rank','os','od',0,0,0,A,N))
    block('rank(rs:readbuf,rd:mutbuf,mask:u64,feasible:u64,ties:u64,best:u64,choice:u64)')
    i=add(32,mul('mask',2))
    bias=get('rs',0)
    positive=add(get('rd',i),shl(bias,12))
    negative=add(get('rd',add(i,1)),shl(inv(bias),12))
    worst=lowest(positive,negative)
    admiss=ge(worst,SHIFT<<12)
    cost=plus(*(sel(atbit('mask',j),get('rs',3+3*j),0)for j in range(12)))
    improve=both(admiss,lt(cost,'best'))
    same=both(admiss,eq(cost,'best'))
    nextbest=sel(improve,cost,'best')
    chosen=sel(improve,'mask','choice')
    num=sel(improve,1,add('ties',ind(same)))
    good=add('feasible',ind(admiss))
    put('rd',i,worst);put('rd',add(i,1),cost)
    k=add('mask',1)
    branch(lt(k,N),goto('rank','rs','rd',k,good,num,nextbest,chosen),
           goto('commit','rs','rd',good,num,nextbest,chosen))
    block('commit(si:readbuf,so:mutbuf,nok:u64,ntie:u64,cost:u64,id:u64)')
    for k,nm in enumerate(['nok','ntie','cost','id']):put('so',k,nm)
    put('so',4,get('si',0))
    put('so',5,get('si',37))
    put('so',6,get('so',32))
    for j in range(12):
        a=get('si',1+3*j);b=get('si',2+3*j)
        put('so',8+j,sel(atbit('id',j),b,a))
        put('so',20+j,a)
    branch(gt('nok',0),'done()','refused()')
    block('refused()');ret(2)
    end()
def generate():
    start()
    readout()
    edit()
    return '\n'.join(lines)+'\n'
if __name__=='__main__':
    p=Path(__file__).resolve().with_name('temporal_edit.hepta')
    with p.open('xb')as f:f.write(generate().encode('ascii'))
    print(len(lines),p.stat().st_size)
