"""Generate a scalar HIA v9 two-fragment execution engine. No token or answer interface."""
from pathlib import Path


def generate():
    lines=['hia-asm.v1 hepta.hia.program.v9 scan_executor']
    constants={}
    def start(name,args):
        constants.clear()
        sig=','.join(x+':u64'for x in args)
        lines.extend([f'fn {name}({sig}) -> (u64) effects(trap) entry(start)',f'block start({sig})'])
    def use(x):
        if not isinstance(x,int):return x
        if x not in constants:
            name='k'+str(x)
            lines.append('  '+name+':u64 = const() {"value":'+str(x)+'}')
            constants[x]=name
        return constants[x]
    def op(name,*a):
        src=','.join(use(x)for x in a)
        dest='r'+str(len(lines))
        ty='bool'if name.startswith(('bool.','compare.'))else'u64'
        lines.append(f'  {dest}:{ty} = {name}({src})')
        return dest
    def end(x):lines.extend(['  ret('+x+')','end'])
    def add(a,b):return op('int.add.checked',a,b)
    def mul(a,b):return op('int.mul.checked',a,b)
    def band(a,b):return op('bit.and',a,b)
    def bor(a,b):return op('bit.or',a,b)
    def sl(a,b):return op('int.shl.checked',a,b)
    def field(a,pos,mask):return band(op('int.shr.checked',a,pos)if pos else a,mask)
    def eq(a,b):return op('compare.eq',a,b)
    def ne(a,b):return op('compare.ne',a,b)
    def ge(a,b):return op('compare.ge',a,b)
    def sel(c,a,b):return op('select',c,a,b)
    def both(*a):
        out=a[0]
        for v in a[1:]:out=op('bool.and',out,v)
        return out
    def either(a,b):return op('bool.or',a,b)
    # Low 16 bits encode one short pattern, width and repetition. High 16 store another.
    start('step',('state','packet'))
    low=field('state',0,511)
    width=field('state',9,3)
    copies=field('state',11,15)
    saved=field('state',16,65535)
    mode=field('state',32,3)
    ns=field('packet',11,31)
    sym=field('packet',8,7)
    ct=field('packet',6,3)
    reps=field('packet',3,7)
    port=field('packet',1,3)
    active=field('packet',0,1)
    count=add(width,ct)
    period=mul(sel(eq(copies,0),1,copies),reps)
    size=mul(count,period)
    pattern=bor(sl(low,mul(ct,3)),sel(eq(ct,2),mul(sym,9),sym))
    fragment=bor(bor(pattern,sl(count,9)),sl(sel(eq(count,0),0,period),11))
    full=eq(port,3)
    moving=both(ne(port,0),ne(port,3))
    inert=both(eq(sym,0),eq(ct,0))
    emit=both(ge(sym,1),ge(6,sym),ge(ct,1),ge(2,ct))
    opok=either(both(inert,ge(3,reps)),both(emit,either(eq(reps,1),both(eq(reps,4),eq(ct,1)))))
    live=both(ge(ns,1),ge(14,ns),ne(ns,7))
    ok=both(ge(65535,'packet'),ge((1<<34)-1,'state'),eq(active,1),
            either(both(full,eq(ns,30)),both(ne(port,3),live)),
            opok,ge(reps,1),ge(3,count),ge(12,period),ge(24,size),
            either(eq(ct,0),ge(1,copies)),
            either(ne(count,0),eq(reps,1)),
            either(eq(port,0),both(inert,eq(reps,1),ge(count,1))),
            either(either(eq(port,0),full),both(eq(saved,0),eq(mode,0))))
    new=sel(moving,0,fragment)
    old=sl(sel(moving,fragment,saved),16)
    layout=sl(sel(moving,port,mode),32)
    final=sel(full,1<<34,0)
    end(sel(ok,bor(bor(new,old),bor(layout,final)),1<<35))
    start('finish',('state',))
    ready=both(ge('state',1<<34),ge((1<<35)-1,'state'))
    slot=field('state',0,65535)
    old=field('state',16,65535)
    first=eq(field('state',32,3),1)
    end(sel(ready,bor(sel(first,old,slot),sl(sel(first,slot,old),16)),0))
    start('item',('fragment','index'))
    w=field('fragment',9,3)
    r=field('fragment',11,15)
    off=op('int.rem.checked','index',sel(eq(w,0),1,w))
    text=op('int.shr.checked','fragment',mul(off,3))
    end(sel(ge('index',mul(w,r)),0,band(text,7)))
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    print(generate(),end='')
