"""HIA v9 generated finite integer kernels for ordered selections on at most 30 x 10."""
from pathlib import Path
from hashlib import sha256
import ctypes as C,sys,struct,subprocess,json
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
NAMES=('ask','cell','measure','scope','answer','replay','wide','what','owner','unit','eq','use','anchor','valid','pair')
FUNCS=('typedbank','typedunit','typedrow','typedfilter','typedanswer','typedpair')
NR,NC=30,10
def need(x,m):
    if not x:raise ValueError(m)
def sha(b):return sha256(b).hexdigest()
def program(name,weights):
    need(tuple(weights)==NAMES and all(len(v)==12 and all(type(i)is int and abs(i)<=64 for i in v)for v in weights.values()),'weights')
    L=['hia-asm.v2 hepta.hia.program.v9 '+name,
       f'fn {name}(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(begin)','block begin(*)']
    const={}
    def emit(expr,t='i64'):
        v='q'+str(len(L))
        L.append(f'  {v}:{t} = {expr}')
        return v
    def val(v,t='i64'):
        if type(v)is str:return v
        if (v,t)not in const:const[v,t]=emit('const '+str(int(v)),t)
        return const[v,t]
    def op(f,a,b):return emit(f'int.{f}.checked({val(a)},{val(b)})')
    def add(a,b):return op('add',a,b)
    def sub(a,b):return op('sub',a,b)
    def mul(a,b):return op('mul',a,b)
    def div(a,b):return op('div',a,b)
    def mod(a,b):return sub(a,mul(div(a,b),b))
    def comp(f,a,b):return emit(f'compare.{f}({val(a)},{val(b)})','bool')
    def gt(a,b):return comp('gt',a,b)
    def ge(a,b):return comp('ge',a,b)
    def eq(a,b):return comp('eq',a,b)
    def bit(f,a,b):return emit(f'bool.{f}({a},{b})','bool')
    def both(a,*xs):
        for b in xs:a=bit('and',a,b)
        return a
    def anyof(a,*xs):
        for b in xs:a=bit('or',a,b)
        return a
    def pick(c,a,b):return emit(f'select({c},{val(a)},{val(b)})')
    def num(c):return pick(c,1,0)
    def yes(a):return gt(a,0)
    def no(c):return eq(num(c),0)
    def mux(c,a,b):return yes(pick(c,num(a),num(b)))
    def cast(a,t):return emit('int.cast('+a+') {"mode":"wrap"}',t)
    def load(i):return cast(emit('buffer.load.u64.le(a,'+val(8*i,'usize')+')','u64'),'i64')
    def save(i,x):
        a=cast(x,'u64');off=val(i*8,'usize')
        L.append(f'  _ = buffer.store.u64.le(o,{off},{a})')
    def read(bounds):
        args=[load(i)for i in range(len(bounds))]
        ok=both(*(both(ge(x,l),ge(h,x))for x,(l,h) in zip(args,bounds,strict=True)))
        return len(args),ok,[pick(ok,x,0)for x in args]
    def total(xs):
        z=0
        for x in xs:z=add(z,x)
        return z
    def pack(bits):return total(pick(x,1<<i,0)for i,x in enumerate(bits))
    def bits(m,n):return [eq(mod(div(m,1<<i),2),1)for i in range(n)]
    def dot(k,xs):return total(pick(x,w,0)for x,w in zip(xs,weights[k],strict=True)if w)
    def score(k,m):return dot(k,bits(m,12))
    def best(values,n):
        top=0;v=values[0]
        for i,x in list(enumerate(values))[1:]:
            change=both(gt(n,i),gt(x,v))
            top=pick(change,i,top);v=pick(change,x,v)
        return top
    def AND(a,b):return [both(x,y)for x,y in zip(a,b,strict=True)]
    def IF(c,a,b):return [mux(c,x,y)for x,y in zip(a,b,strict=True)]
    def DIFF(a,b):return [both(x,no(y))for x,y in zip(a,b,strict=True)]
    def has(a):return anyof(*a)
    CMAX=(1,NC);PAIR=(0,4095);S=(0,1)
    if name=='typedbank':
        count,ok,(m,)=read([PAIR])
        fields=bits(m,12)
        out=[dot(k,fields)for k in NAMES]
    elif name=='typedunit':
        count,ok,args=read([CMAX]+[PAIR,(0,1<<23),PAIR]*NC)
        n=args[0];unit=[];equal=[]
        for i in range(NC):
            u,q,p=args[1+3*i:4+3*i];flags=bits(p,12)
            unit.append(add(score('unit',u),q))
            equal.append(add(add(dot('eq',flags),pick(flags[0],4,0)),pick(flags[3],0,-40)))
        out=[best(unit,n),best(equal,n),*unit,*equal]
    elif name=='typedanswer':
        count,ok,args=read([CMAX]+[PAIR,PAIR,S,(-(1<<24),1<<24)]*NC)
        n=args[0];scores=[]
        for i in range(NC):
            a,o,c,b=args[1+4*i:5+4*i]
            scores.append(add(add(b,score('what',a)),pick(yes(c),score('owner',o),0)))
        out=[best(scores,n),*scores]
    elif name=='typedpair':
        count,ok,(n,idx,*masks)=read([CMAX,(0,NC-1)]+[PAIR]*NC);ok=both(ok,gt(n,idx))
        choose=[]
        for i,m in enumerate(masks):
            f=bits(m,12)
            allow=anyof(both(f[1],no(f[3]),f[0]),f[7])
            choose.append(both(gt(n,i),anyof(eq(idx,i),both(allow,yes(dot('pair',f))))))
        out=[pack(choose)]
    elif name in ('typedrow','typedfilter'):
        M=(0,(1<<NR)-1);rank=(0,63)
        bounds=[(1,NR),M,M,M,M,M,M]+[S]*13+[(-2,3),(-1,1),S,S,S,rank,rank,S,S,S,PAIR,S,(-1,1),S]
        count,ok,a=read(bounds+[(0,NR),rank,rank]*NR+([M,M]if name=='typedfilter'else[]))
        if name=='typedfilter':a,finalMasks=a[:-2],a[-2:]
        (n,old0,prior0,all0,any0,orig0,valid0,anch,either,implied,these,comparison,implicit,tied,
         other,exclude,exception,opened,neg,ext,operation,direction,positional,orderable,floor,
         threshold,zero,defined,after,missing,validMask,mark,markTest,numeric)=a[:len(bounds)]
        eqid=a[len(bounds)::3];ranks=a[len(bounds)+1::3];rounded=a[len(bounds)+2::3]
        active=[gt(n,i)for i in range(NR)]
        limit=pack(active)
        ok=both(ok,*(ge(limit,x)for x in (old0,prior0,all0,any0,orig0,valid0)),yes(zero),
                anyof(eq(operation,3),yes(threshold)),eq(num(eq(direction,0)),sub(1,ext)))
        old,prior,common,union,original,valid=[bits(b,NR)for b in (old0,prior0,all0,any0,orig0,valid0)]
        nold=total(map(num,old))
        if name=='typedrow':
            relevant=IF(yes(anch),IF(anyof(yes(either),no(has(common))),union,common),active)
            nprior=total(map(num,prior))
            partial=both(yes(nold),gt(n,nold))
            overlap=has(AND(relevant,old));otherex=anyof(yes(other),yes(exclude))
            use=[yes(implied),yes(these),yes(comparison),yes(implicit),yes(tied),eq(anch,0),eq(nold,1),
                 yes(anch),both(overlap,yes(anch)),otherex,both(yes(opened),eq(these,0)),eq(0,0)]
            subset=both(partial,yes(dot('use',use)),anyof(eq(anch,0),overlap))
            older=both(gt(nprior,nold),has(AND(old,prior)))
            scope=IF(otherex,IF(older,prior,active),IF(subset,old,active))
            first=IF(yes(anch),AND(scope,relevant),scope)
            base=IF(both(yes(anch),no(has(first))),relevant,first)
            invert=both(yes(neg),yes(anch),eq(operation,3),eq(ext,0))
            inv=IF(invert,DIFF(scope,base),base)
            remove=both(otherex,eq(tied,0))
            removed=IF(remove,IF(both(yes(anch),yes(exception)),DIFF(scope,inv),DIFF(inv,old)),inv)
            expand=both(yes(tied),anyof(both(yes(anch),has(relevant)),partial))
            source=IF(yes(anch),relevant,old)
            src=[pick(use_i,eid,0)for use_i,eid in zip(source,eqid)]
            peers=[both(active[i],no(source[i]),yes(v),anyof(*(eq(v,s)for s in src)))for i,v in enumerate(eqid)]
            found=both(expand,has(peers))
            recover=both(expand,no(found),eq(anch,0),no(otherex))
            tiedRows=IF(found,peers,IF(recover,old,removed))
            out=[pack(row)for row in (relevant,scope,base,inv,removed,tiedRows)]
            out.extend((num(expand),num(found),num(recover),num(subset),num(older),pack(use)))
        else:
            ok=both(ok,*(ge(limit,x)for x in finalMasks))
            relevant,tiedRows=[bits(x,NR)for x in finalMasks]
            # Comparisons operate on integer order embeddings of the actual JS numbers.
            compare=[]
            for i,x in enumerate(ranks):
                y=pick(yes(floor),rounded[i],x)
                good=anyof(both(eq(operation,1),gt(y,threshold)),both(eq(operation,-1),gt(threshold,y)),
                           both(eq(operation,2),ge(y,threshold)),both(eq(operation,-2),ge(threshold,y)),
                           both(eq(operation,0),eq(y,threshold)))
                compare.append(both(tiedRows[i],yes(x),eq(num(good),sub(1,neg))))
            ranked=AND(tiedRows,list(map(yes,ranks)))
            extrema=both(yes(orderable),has(ranked),eq(positional,0))
            sign=eq(direction,1);bestValue=-128;bestPos=-128
            values=[];positions=[]
            for i,x in enumerate(ranks):
                v=pick(sign,x,sub(0,x));j=pick(sign,i,-i)
                values.append(v);positions.append(j)
                bestValue=pick(both(ranked[i],gt(v,bestValue)),v,bestValue)
                bestPos=pick(both(tiedRows[i],gt(j,bestPos)),j,bestPos)
            topRows=IF(extrema,AND(ranked,[eq(x,bestValue)for x in values]),AND(tiedRows,[eq(j,bestPos)for j in positions]))
            useExt=both(yes(ext),has(tiedRows),eq(tied,0))
            check=both(eq(tied,0),eq(anch,0))
            byValid=both(anyof(yes(defined),yes(after)),yes(missing),yes(score('valid',validMask)),eq(opened,0))
            marked=[]
            for i,x in enumerate(ranks):
                keep=anyof(both(eq(markTest,0),eq(x,zero)),both(eq(markTest,1),gt(x,zero)),both(eq(markTest,-1),gt(zero,x)))
                marked.append(both(tiedRows[i],yes(x),keep))
            screened=IF(byValid,IF(yes(neg),DIFF(tiedRows,valid),AND(tiedRows,valid)),IF(both(yes(mark),yes(numeric)),marked,tiedRows))
            filtered=IF(eq(operation,3),IF(useExt,topRows,IF(check,screened,tiedRows)),compare)
            fallback=IF(both(yes(nold),eq(anch,0),eq(comparison,0)),old,IF(has(original),original,IF(has(relevant),relevant,active)))
            final=IF(has(filtered),filtered,fallback)
            out=[pack(filtered),pack(final)]
    else:raise ValueError(name)
    for k,x in enumerate(out):save(k,pick(ok,x,0))
    save(len(out),pick(ok,0,1))
    done=val(0,'u32');L+=['  ret('+done+')','end']
    return '\n'.join(L)+'\n',count,len(out)
def build(deps,td,name,w):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as hia
    src,n,m=program(name,w)
    obj=asm.assemble_program(src)
    code=hia.emit_program_machine(obj,foreign_buffer_exports=((name,4096),))
    need(code.implementation_sha256==COMPILER,'compiler')
    a,b=[Path(td)/(name+x+'.so')for x in 'ab']
    for dest in (a,b):hia.compile_program_machine(code,program=obj,output=dest,linker='ld')
    need(a.read_bytes()==b.read_bytes(),'relink')
    f=getattr(C.CDLL(str(a.resolve())),name)
    f.argtypes=[C.c_void_p,C.c_size_t]*2;f.restype=C.c_uint64
    ri=struct.Struct('<'+'q'*n);ro=struct.Struct('<'+'q'*(m+1))
    def run(*args):
        x=ri.pack(*args);y=C.create_string_buffer(ro.size)
        need(f(x,len(x),y,ro.size)==0,'kernel')
        return ro.unpack(y.raw)
    return run,dict(source=sha(src.encode()),core=obj.sha256,object=code.sha256,elf=sha(a.read_bytes()),
         elf_bytes=a.stat().st_size,instructions=src.count(' = '),inputs=n,outputs=m+1)
