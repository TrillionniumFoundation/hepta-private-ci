"""Generate a scalar HIA v9 bounded push and pop control. No token or answer interface."""
from pathlib import Path


def generate():
    lines=['hia-asm.v1 hepta.hia.program.v9 pizza_executor']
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
    start('step',('status','word'))
    old=field('status',0,3)
    active=field('status',2,1)
    ns=field('word',11,31)
    action=field('word',8,7)
    leaf=field('word',4,15)
    subject=field('word',2,3)
    push=field('word',0,3)
    hold=eq(action,1)
    finish=eq(action,4)
    emit=both(ne(action,1),ne(action,4))
    opening=either(eq(action,3),eq(action,6))
    popping=either(eq(action,5),eq(action,6))
    prior=either(opening,finish)
    clear=sel(prior,add(active,old),0)
    depth=add(sel(prior,0,old),add(field(push,0,1),field(push,1,1)))
    tail=sel(popping,depth,0)
    new=sel(finish,8,bor(sel(popping,0,depth),sel(opening,4,sl(active,2))))
    ok=both(ge(7,'status'),ge(65535,'word'),ge(action,1),ge(6,action),ge(3,depth),
            ge(9,leaf),ne(leaf,3),ge(2,subject),
            either(emit,eq(band('word',255),0)),
            either(both(finish,eq(ns,30)),both(ne(action,4),ge(26,ns))),
            either(both(opening,ne(subject,0)),either(eq(active,1),either(hold,finish))),
            either(ne(subject,0),both(ne(action,3),ne(action,6))))
    out=bor(bor(bor(new,sl(clear,5)),bor(sl(tail,8),sl(subject,11))),
            bor(bor(sl(push,13),sl(leaf,15)),bor(sel(opening,1<<19,0),bor(sel(finish,1<<20,0),sel(hold,1<<21,0)))))
    end(sel(ok,out,16))
    return '\n'.join(lines)+'\n'


if __name__=='__main__':print(generate(),end='')
