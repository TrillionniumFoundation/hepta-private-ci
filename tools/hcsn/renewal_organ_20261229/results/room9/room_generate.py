"""Generate straight-line HIA v9 arithmetic for nine-room predecessor memory.
No state or transition tables, no corpus. All constants are mathematical radices.
"""
from math import comb,perm
from pathlib import Path
import json
ROOMS=9
def B(n):return 1+sum(perm(n,i) for i in range(2,n+1))
def C(k):return comb(9,k)*(k-1)**k*B(9-k)
def offset(k,frozen=False):
    return (0 if frozen else 9)+B(9)+sum(C(i)*(1 if frozen else i) for i in range(2,k))
N=offset(10)
M=offset(10,True)
assert N==1995394186 and M==247333536
def start():
    global serial,lines
    serial=0
    lines=['hia-asm.v1 hepta.hia.program.v9 hepta_room_history']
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
def call(fn,*args):return o('call',*args,attr=' {"function":"'+fn+'"}')
def at(a,i):return band(shr(a,mul(4,i)),15)
def before(mask,i):return at(mul(mask,0x1111111110),i)
def write(a,i,v):return xor(a,shl(xor(at(a,i),v),mul(4,i)))
def merge(a,i,v):return bor(a,shl(v,mul(4,i)))
def clear(a,i):return band(a,o('bit.not',shl(15,mul(4,i))))
def unmark(a,i):return band(a,o('bit.not',shl(1,mul(4,i))))
def ret(v):
    emit('  ret('+v+')')
def end():emit('end')
def scalar(name,params):
    ps=','.join(name+':u64' for name in params)
    emit('fn '+name+'('+ps+') -> (u64) effects(trap) entry(main)')
    block('main('+ps+')')
def radices(k,freeze):
    off=0;span=B(9);deg=1;ways=1
    for i in range(2,10):
        match=eq(k,i)
        off=sel(match,sel(freeze,offset(i,True),offset(i)),off)
        span=sel(match,B(9-i),span)
        deg=sel(match,(i-1)**i,deg)
        ways=sel(match,comb(9,i),ways)
    return off,span,deg,ways
def encode():
    scalar('pack',('raw','frozen'))
    freeze=eq('frozen',1)
    last=band('raw',15)
    # Locate the unique nonempty terminal chain by walking inverse links.
    active=inv=mask=sink=0
    for i in range(1,10):
        y=at('raw',i)
        live=gt(y,0)
        active=add(active,ind(live))
        inv=sel(live,write(inv,y,i),inv)
        mask=sel(live,bor(mask,1<<(4*i)),mask)
        sink=sel(both(live,eq(at('raw',y),0)),y,sink)
    chain=t=0
    for _ in range(9):
        live=gt(sink,0)
        chain=sel(live,add(mul(chain,16),sink),chain)
        mask=unmark(mask,sink)
        t=add(t,ind(live))
        sink=at(inv,sink)
    k=sub(add(active,ind(gt(t,0))),t)
    base,Bn,D,ways=radices(k,freeze)
    # Lexicographic k-subset index and no-self-loop function index.
    left=k;cr=fr=0
    prefix=mul(mask,0x1111111110)
    for i in range(1,10):
        member=eq(at(mask,i),1)
        take=div(mul(ways,left),10-i)
        cr=sel(member,cr,add(cr,take))
        ways=sel(member,take,sub(ways,take))
        left=sub(left,ind(member))
        y=at('raw',i)
        digit=sub(at(prefix,y),ind(gt(y,i)))
        fr=sel(member,add(mul(fr,sub(k,1)),digit),fr)
    ordinal=add(mul(cr,D),fr)
    ordinal=sel(freeze,ordinal,add(mul(ordinal,k),at(prefix,last)))
    # Shortlex ordered terminal chain among the unused rooms.
    available=xor(0x1111111110,mask)
    n=sub(9,k);suffix=0;length_order=1;ways=1
    for j in range(9):
        active=gt(t,j)
        if j>=2:length_order=sel(active,add(length_order,ways),length_order)
        width=sub(n,j)
        x=at(chain,j)
        suffix=sel(active,add(mul(suffix,width),before(available,x)),suffix)
        ways=mul(ways,width)
        available=unmark(available,x)
    tail=sel(gt(t,0),add(length_order,suffix),0)
    full=add(add(base,mul(ordinal,Bn)),tail)
    single=sel(freeze,0,last)
    acyclic=sel(gt(t,0),add(tail,sel(freeze,0,9)),single)
    ret(sel(eq(k,0),acyclic,full));end()
def decode():
    scalar('unpack',('code','frozen'))
    freeze=eq('frozen',1)
    k=0
    for i in range(2,10):
        k=sel(ge('code',sel(freeze,offset(i,True),offset(i))),i,k)
    base,Bn,D,ways=radices(k,freeze)
    diff=sub('code',base)
    cyclic=gt(k,0)
    scale=sel(cyclic,k,1)
    radix=sel(cyclic,sub(k,1),1)
    ordinal=div(diff,Bn)
    lrank=sel(freeze,0,rem(ordinal,scale))
    ordinal=sel(freeze,ordinal,div(ordinal,scale))
    cr=div(ordinal,D)
    fr=rem(ordinal,D)
    skip=sel(freeze,0,9)
    tail=sel(cyclic,rem(diff,Bn),sel(gt('code',skip),sub('code',skip),0))
    # Reconstruct C as an ordered packed vector and the remaining symbols as a queue.
    left=k;used=rest=0;count=0
    for i in range(1,10):
        take=div(mul(ways,left),10-i)
        member=lt(cr,take)
        used=sel(member,merge(used,count,i),used)
        rest=sel(member,rest,merge(rest,sub(i-1,count),i))
        count=add(count,ind(member))
        cr=sel(member,cr,sub(cr,take))
        ways=sel(member,take,sub(ways,take))
        left=sub(left,ind(member))
    last=sel(cyclic,at(used,lrank),'code')
    raw=0
    for j in range(8,-1,-1):
        active=gt(k,j)
        digit=rem(fr,radix)
        room=at(used,j)
        pred=at(used,add(digit,ind(ge(digit,j))))
        raw=sel(active,merge(raw,room,pred),raw)
        fr=sel(active,div(fr,radix),fr)
    # Nonempty terminal chain length and lexicographic index.
    n=sub(9,k)
    t=sel(gt(tail,0),2,0)
    ordinal=sel(gt(tail,0),sub(tail,1),0)
    ways=mul(n,sub(n,1))
    for j in range(2,9):
        grow=both(both(gt(t,0),gt(n,j)),ge(ordinal,ways))
        t=sel(grow,add(t,1),t)
        ordinal=sel(grow,sub(ordinal,ways),ordinal)
        ways=sel(grow,mul(ways,sub(n,j)),ways)
    prev=0
    for j in range(9):
        active=gt(t,j)
        blocksize=sel(active,div(ways,sel(active,sub(n,j),1)),1)
        pos=div(ordinal,blocksize)
        x=at(rest,pos)
        ordinal=rem(ordinal,blocksize)
        m=sub(shl(1,mul(pos,4)),1)
        rest=bor(band(rest,m),band(shr(rest,4),o('bit.not',m)))
        if j==0:
            last=sel(both(active,eq(k,0)),x,last)
        else:
            raw=sel(active,merge(raw,prev,x),raw)
        prev=x;ways=blocksize
    ret(bor(raw,last));end()
def power9(i):
    a=sel(gt(i,0),sub(i,1),0)
    u=1
    for j in range(4):
        u=sel(gt(band(a,1<<j),0),mul(u,9**(1<<j)),u)
    return u
def direct32():
    table=div('old',10);last=rem('old',10)
    admit=both(both(gt('y',0),lt('y',10)),cmp('ne','y',last))
    weight=power9('y')
    prior=rem(div(table,weight),9)
    digit=sub(last,ind(gt(last,'y')))
    table=sel(admit,add(table,mul(sub(digit,prior),weight)),table)
    last=sel(admit,'y',last)
    d=rem(div(table,power9('q')),9)
    return add(mul(table,10),last),sel(eq('q',0),last,add(d,ind(ge(d,'q'))))
def dense(mode):
    # Once every room has a nonzero predecessor, k=9 is absorbing.
    flag=mode=='fast32'
    rank=shr(add('hold',1),1) if flag else 'hold'
    z=sub(rank,offset(9));word=div(z,9);last=add(rem(z,9),1)
    move=both(gt('hy',0),lt('hy',10))
    loc=mul(sub(9,sel(move,'hy',9)),3)
    change=both(move,cmp('ne','hy',last))
    old=band(shr(word,loc),7)
    digit=sub(sub(last,1),ind(gt(last,'hy')))
    word=sel(change,xor(word,shl(xor(old,digit),loc)),word)
    last=sel(move,'hy',last)
    code=add(add(offset(9)-1,mul(word,9)),last)
    qloc=mul(sub(9,'hq'),3)
    p=add(band(shr(word,qloc),7),1)
    ans=sel(eq('hq',0),last,add(p,ind(ge(p,'hq'))))
    if flag:
        known=sel(eq('hy',10),band('hold',1),ind(gt('hy',0)))
        code=sub(mul(code,2),known)
        ans=sel(both(eq('hq',0),eq(known,0)),0,ans)
    return code,ans
def calc(mode):
    if mode=='radix32':return direct32()
    flag=mode in ('room32','plain41')
    compact=mode in ('room31','room32')
    if mode in ('roomfreeze','roomread'):
        raw=call('unpack','old',1)
        return 'old',at(raw,'q')
    x=shr(add('old',1),1) if flag else 'old'
    raw=call('unpack',x,0) if compact else x
    last=band(raw,15)
    change=both(both(gt('y',0),lt('y',10)),cmp('ne','y',last))
    moved=write(write(raw,'y',last),0,'y')
    after=sel(change,moved,raw)
    updated=call('pack',after,0) if compact else after
    answer=at(after,'q')
    if flag:
        known=sel(eq('y',10),band('old',1),ind(gt('y',0)))
        updated=sub(mul(updated,2),known)
        answer=sel(both(eq('q',0),eq(known,0)),0,answer)
    return updated,answer
LIMITS=dict(room31=N,room32=2*N-1,fast31=N,fast32=2*N-1,plain40=1<<40,plain41=(1<<41)-1,
            radix32=10*9**9,roomfreeze=N,roomread=M)
def entry(name,limit):
    emit('fn '+name+'(src:readbuf,dst:mutbuf) -> (u32) effects(read,write,trap) entry(size)')
    block('size(src:readbuf,dst:mutbuf)')
    n=o('buffer.len','src',kind='usize')
    m=o('buffer.len','dst',kind='usize')
    zero=const(0,'usize');eight=const(8,'usize')
    check=both(eq(n,o('int.add.checked',m,eight,kind='usize')),
               both(gt(m,zero),eq(o('int.rem.checked',m,eight,kind='usize'),zero)))
    emit('  branch '+check+' seed(src,dst,'+zero+','+m+') bad()')
    block('seed(a:readbuf,b:mutbuf,start:usize,nbytes:usize)')
    code=o('buffer.load.u64.le','a','start')
    valid=lt(code,limit)
    if name in ('plain40','plain41','radix32'):
        raw=shr(add(code,1),1) if name=='plain41' else code
        last=rem(raw,10) if name=='radix32' else band(raw,15)
        valid=both(valid,lt(last,10))
        if name!='radix32':
            for i in range(1,10):
                d=at(raw,i)
                valid=both(valid,both(lt(d,10),cmp('ne',d,i)))
                valid=both(valid,o('bool.or',gt(last,0),eq(d,0),kind='bool'))
    emit('  branch '+valid+' init(a,b,start,nbytes,'+code+') bad()')
    block('init(c:readbuf,d:mutbuf,origin:usize,extent:usize,seedcode:u64)')
    z=call('pack',call('unpack','seedcode',0),1) if name=='roomfreeze' else 'seedcode'
    emit('  jump loop(c,d,origin,extent,'+z+')')
    block('loop(s:readbuf,r:mutbuf,i:usize,span:usize,state:u64)')
    nextpos=o('int.add.checked','i',const(8,'usize'),kind='usize')
    cmd=o('buffer.load.u64.le','s',nextpos)
    a=band(cmd,15);b=shr(cmd,4)
    if name in ('roomfreeze','roomread'):valid=both(eq(a,10),both(gt(b,0),lt(b,10)))
    else:valid=both(lt(a,11),lt(b,10))
    fast=name.startswith('fast')
    enter='gate' if fast else 'act'
    emit('  branch '+valid+' '+enter+'(s,r,i,'+nextpos+',span,state,'+a+','+b+') bad()')
    if fast:
        block('gate(ga:readbuf,gb:mutbuf,gi:usize,gj:usize,gn:usize,gold:u64,gy:u64,gq:u64)')
        threshold=offset(9) if name=='fast31' else 2*offset(9)-1
        test=ge('gold',threshold)
        emit('  branch '+test+' hot(ga,gb,gi,gj,gn,gold,gy,gq) act(ga,gb,gi,gj,gn,gold,gy,gq)')
        block('hot(hin:readbuf,hout:mutbuf,hi:usize,hj:usize,hn:usize,hold:u64,hy:u64,hq:u64)')
        hcode,hans=dense(name)
        hval=bor(hcode,shl(hans,48))
        o('buffer.store.u64.le','hout','hi',hval,kind=None)
        again=lt('hj','hn')
        emit('  branch '+again+' loop(hin,hout,hj,hn,'+hcode+') done()')
    block('act(input:readbuf,output:mutbuf,at:usize,nxt:usize,total:usize,old:u64,y:u64,q:u64)')
    code,ans=calc(name.replace('fast','room'))
    val=bor(code,shl(ans,48))
    o('buffer.store.u64.le','output','at',val,kind=None)
    more=lt('nxt','total')
    emit('  branch '+more+' loop(input,output,nxt,total,'+code+') done()')
    block('bad()');ret(const(1,'u32'))
    block('done()');ret(const(0,'u32'))
    end()
def generate():
    start()
    encode();decode()
    for name,limit in LIMITS.items():entry(name,limit)
    return '\n'.join(lines)+'\n'
if __name__=='__main__':
    p=Path(__file__).resolve().with_name('room9.hepta')
    with p.open('xb') as f:f.write(generate().encode('ascii'))
    print(len(lines),p.stat().st_size)
