"""Finite, local transfer relations for the exact temporal kernel accepted by locate.py."""
from dataclasses import dataclass,field
from decode import need
from locate import slot


def bv(x,n=64):
    return f'(_ bv{x} {n})'


def app(name,*args):
    return '('+name+' '+' '.join(args)+')'


def eq(a,b):
    return app('=',a,b)


def neg(x):
    return app('not',x)


def nz(x):
    return neg(eq(x,bv(0)))


def cast(x,n):
    return app(f'(_ zero_extend {n})',x)


def bits(x,hi,lo):
    return app(f'(_ extract {hi} {lo})',x)


def decl(name,n=64):
    return f'(declare-const {name} (_ BitVec {n}))'


def ifelse(c,a,b):
    return app('ite',c,a,b)


def bit(c):
    return ifelse(c,bv(1),bv(0))


def cat(*words):
    result=words[0]
    for item in words[1:]:
        result=app('concat',result,item)
    return result


def add65(a,b):
    return app('bvadd',cast(a,1),cast(b,1))


def reverse(x):
    return cat(*(bits(x,i+7,i) for i in range(0,64,8)))


def checked_end(start,size):
    return app('bvult',add65(start,size),bv(1<<64,65))


@dataclass
class Transfer:
    regs:dict
    flags:dict=field(default_factory=dict)
    # Index and bytes for the single permitted external memory access in a transfer.
    external:tuple|None=None
    dispatched:bool=False

    def branch(self,kind):
        c,z=self.flags['carry'],self.flags['zero']
        return {'b':c,'ae':neg(c),'e':z,'ne':neg(z),
                'a':app('and',neg(c),neg(z)),'be':app('or',c,z)}[kind]

    def copy(self):
        return Transfer(self.regs.copy(),self.flags.copy(),self.external,self.dispatched)

    def instruction(self,text):
        op,_,tail=text.partition(' ')
        regs=self.regs
        x,_,y=tail.partition(',')
        if op=='movabs':
            regs[x]=bv(int(y,16))
        elif op=='mov':
            if y=='[rax+0x0]':
                need(self.external is None,'one load')
                self.external=('load',regs['rax'])
                # Little endian memory load. Input symbols b0 to b7 are in increasing address order.
                regs[x]=cat(*(f'b{k}' for k in range(7,-1,-1)))
            elif x=='[rax+0x0]':
                need(self.external is None,'one store')
                self.external=('store',regs['rax'],*[bits(regs[y],8*i+7,8*i) for i in range(8)])
            else:
                regs[x]=regs[y]
        elif op in ('cmp','sub','add','test','and','or'):
            rule={'cmp':'bvsub','sub':'bvsub','add':'bvadd','test':'bvand','and':'bvand','or':'bvor'}[op]
            a,b=regs[x],regs[y]
            result=app(rule,a,b)
            carry=(app('bvult',a,b) if rule=='bvsub' else
                   app('bvult',result,a) if rule=='bvadd' else 'false')
            self.flags=dict(carry=carry,zero=eq(result,bv(0)))
            if op not in ('cmp','test'):
                regs[x]=result
        elif op.startswith('set'):
            need(x=='al','low byte')
            regs['rax']=cat(bits(regs['rax'],63,8),ifelse(self.branch(op[3:]),bv(1,8),bv(0,8)))
        elif op=='mul':
            product=app('bvmul',cast(regs['rax'],64),cast(regs[x],64))
            regs.update(rax=bits(product,63,0),rdx=bits(product,127,64))
            self.flags.clear()  # no reliance on unspecified ZF after MUL
        elif op in ('shr','shl'):
            count=app('bvand',regs['rcx'],bv(63)) if y=='cl' else bv(int(y,16)&63)
            regs[x]=app('bvlshr' if op=='shr' else 'bvshl',regs[x],count)
            self.flags.clear()
        elif op=='not':
            regs[x]=app('bvnot',regs[x])
        elif op=='bswap':
            regs[x]=reverse(regs[x])
        else:
            raise ValueError(('outside the matched arithmetic region',text))


def transfer(m,lo,hi,initial,*,wrapper=False):
    # Single acyclic operation or the checked outer wrapper. The division edge is handled separately.
    positions={m.words[j].address:j for j in range(lo,hi)}
    end=m.words[hi-1].address+m.words[hi-1].size
    positions[end]=hi
    paths=[]
    todo=[(lo,initial,'true')]
    while todo:
        i,state,path=todo.pop()
        while i<hi:
            w=m.words[i]
            text=w.text
            op,_,tail=text.partition(' ')
            if op.startswith('j'):
                cond='true' if op=='jmp' else state.branch(op[1:])
                taken=app('and',path,cond)
                dest=int(tail,16)
                if dest==m.labels['trap']:
                    need(not wrapper and state.external is None,'no memory effect on trap')
                    paths.append((taken,None))
                else:
                    j=positions[dest]
                    need(j>i,'local forward split')
                    todo.append((j,state.copy(),taken))
                if op=='jmp':
                    break
                path=app('and',path,neg(cond))
            elif wrapper and text=='lea rdi,[rbp-0x30]':
                state.regs['rdi']='args'
            elif wrapper and text=='lea rsi,[rbp-0x8]':
                state.regs['rsi']='answer'
            elif wrapper and op=='call':
                # Private stack layout and internal result address checked by Match.
                r=state.regs
                need(int(tail,16)==m.labels['kernel'] and r['rdi']=='args' and r['rsi']=='answer'
                     and [r[slot(k)] for k in (48,40,32,24)]==['src','n','dst','m'],'kernel dispatch')
                state.regs={slot(8):'result'}
                state.flags.clear()
                state.dispatched=True
            elif wrapper and text=='leave':
                pass
            elif wrapper and text=='ret':
                paths.append((path,state))
                break
            else:
                state.instruction(text)
            i+=1
        else:
            need(not wrapper,'wrapper fall-through')
            paths.append((path,state))
    return paths


def reference(ins,inputs):
    # Independent HIA target relation, including the trap predicate.
    op=ins.op
    if op=='const':
        return 'false',bv(ins.imm)
    a=inputs[0]
    if op=='buffer.len':
        return 'false','size'
    if op=='bit.not':
        return 'false',app('bvxor',a,bv((1<<64)-1))
    b=inputs[1]
    if op.startswith('buffer.'):
        outside=app('bvugt',add65(b,bv(8)),cast('size',1))
        return outside,(cat(*(f'b{k}' for k in range(8))) if op=='buffer.load.u64.be' else None)
    if op=='select':
        return 'false',ifelse(eq(a,bv(1)),b,inputs[2])
    kind=op.split('.')[1]
    if kind in ('add','sub','mul'):
        # Both source and target use unsigned u64 here. Widening makes the carry condition explicit.
        symbol={'add':'bvadd','sub':'bvsub','mul':'bvmul'}[kind]
        extra=64 if kind=='mul' else 1
        wide=app(symbol,cast(a,extra),cast(b,extra))
        bad=app('bvuge',wide,bv(1<<64,64+extra)) if op.endswith('checked') else 'false'
        return bad,bits(wide,63,0)
    if kind in ('shl','shr'):
        return app('bvugt',b,bv(63)),app('bvshl' if kind=='shl' else 'bvlshr',a,b)
    if op.startswith('compare.'):
        return 'false',bit(app({'eq':'=','ne':'distinct','lt':'bvult','le':'bvule'}[kind],a,b))
    if op.startswith('bool.'):
        return 'false',bit(app(kind,eq(a,bv(1)),eq(b,bv(1))))
    need(op in ('bit.or','bit.and'),'known target')
    return 'false',app('bv'+kind,a,b)


def relation(m,ins,start,finish):
    pre={}
    declarations=[]
    guards=[]
    inputs=[]
    for i,k in enumerate(ins.args):
        field=slot(m.slots[k][0])
        if field not in pre:
            name='v'+str(i)
            declarations.append(decl(name))
            pre[field]=name
            if m.p.types[k]=='bool':
                guards.append(app('bvule',name,bv(1)))
            if len(m.slots[k])==2:
                pre[slot(m.slots[k][1])]='size'
                declarations.append(decl('size'))
                guards.append(checked_end(name,'size'))
        inputs.append(pre[field])
    if ins.op=='buffer.load.u64.be':
        declarations.extend(decl(f'b{i}',8) for i in range(8))
    paths=transfer(m,start,finish,Transfer(pre.copy()))
    bad,result=reference(ins,inputs)
    claims=[app('or',*[path for path,_ in paths])]
    for path,final in paths:
        if final is None:
            claims.append(app('=>',path,bad))
            continue
        post=[neg(bad)]
        if result is not None:
            post.append(eq(final.regs[slot(m.slots[ins.dest][0])],result))
        if ins.op.startswith(('buffer.load','buffer.store')):
            kind,address,*stored=final.external
            need(kind==ins.op.split('.')[1],'memory operation')
            # Prove the low word here. address_interval() separately lifts this sum and the
            # just-proved 65-bit offset bound to the full non-wrapping memory range.
            post.append(eq(address,bits(add65(inputs[0],inputs[1]),63,0)))
            if kind=='store':
                need(len(stored)==8,'store extent')
                post.append(eq(cat(*stored),inputs[2]))
        else:
            need(final.external is None,'no unrelated memory')
        claims.append(app('=>',path,app('and',*post)))
    return declarations,guards,claims


def foreign(m):
    start,end=m.cover['wrapper']
    names=['src','n','dst','m','result']
    declarations=[decl(n) for n in names]
    init=Transfer(dict(zip(['rdi','rsi','rdx','rcx'],names[:4],strict=True)))
    paths=transfer(m,start+4,end,init,wrapper=True)
    # Reject range A first, then range B, then their nonempty intersection.
    def failure(a,n):
        return ifelse(app('bvugt',n,bv(40)),bv(1),ifelse(eq(n,bv(0)),bv(0),
                     ifelse(eq(a,bv(0)),bv(2),ifelse(checked_end(a,n),bv(0),bv(3)))))
    x,y=failure('src','n'),failure('dst','m')
    overlap=app('and',nz('n'),nz('m'),app('bvugt',add65('src','n'),cast('dst',1)),
                app('bvugt',add65('dst','m'),cast('src',1)))
    status=ifelse(nz(x),x,ifelse(nz(y),y,ifelse(overlap,bv(4),bv(0))))
    declarations.append(f'(define-fun status () (_ BitVec 64) {status})')
    expected=ifelse(nz('status'),app('bvshl','status',bv(32)),cast(bits('result',31,0),32))
    declarations.append(f'(define-fun expected () (_ BitVec 64) {expected})')
    claims=[app('or',*[p for p,_ in paths])]
    for path,final in paths:
        required=eq('status',bv(0)) if final.dispatched else nz('status')
        claims.append(app('=>',path,app('and',required,eq(final.regs['rax'],'expected'))))
    return declarations,[],claims


def address_interval():
    declarations=['(declare-const '+k+' Int)' for k in ('base','size','offset')]
    U=1<<64
    guards=['(>= base 0)','(>= size 0)','(>= offset 0)',f'(< (+ base size) {U})',
            '(<= (+ offset 8) size)']
    claims=[f'(= (mod (+ base offset) {U}) (+ base offset))',
            '(<= base (+ base offset))','(<= (+ base offset 8) (+ base size))',
            f'(< (+ base offset 8) {U})']
    return declarations,guards,claims


def conditions(m):
    # Conditional block exits load a canonical Boolean. Distinct targets are checked in Match.
    claims=[]
    for block,start,_ in m.control.values():
        cond=m.p.edges[block][0]
        if cond is None:
            continue
        st=Transfer({slot(m.slots[cond][0]):'flag'})
        for i in (start,start+1):
            st.instruction(m.words[i].text)
        jump=m.words[start+2].text.split()[0]
        claims.append(eq(st.branch(jump[1:]),eq('flag',bv(0))))
    need(len(claims)==6,'all conditional branches')
    return [decl('flag')],[app('bvule','flag',bv(1))],claims


def left_exact(m):
    # Narrow ranges established in the separate source analysis. Here the width boundary is explicit.
    limits={'v75':1<<28,'v317':(1<<32)-1,'v326':2}
    seen=set()
    guards=[]
    claims=[]
    declarations=[]
    for row,start,end in m.ops.values():
        if row.op!='int.shl.checked':
            continue
        k=row.dest
        seen.add(k)
        amount=m.p.ops[row.args[1]].imm
        declarations.append(decl(k))
        guards.append(app('bvule',k,bv(limits[k])))
        val=app('bvshl',cast(k,64),bv(amount,128))
        claims.append(eq(cast(app('bvshl',k,bv(amount)),64),val))
    need(seen==set(limits),'left shift sites')
    return declarations,guards,claims
