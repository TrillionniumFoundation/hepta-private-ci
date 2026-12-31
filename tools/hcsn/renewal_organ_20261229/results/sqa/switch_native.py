"""Separate HIA v9 programs for migration, commitment and score generation."""
from pathlib import Path
import ctypes as C,sys,struct,hashlib,subprocess,json
def digest(raw):return hashlib.sha256(raw).hexdigest()
def need(x,msg):
    if not x:raise ValueError(msg)
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
NAMES=('ask','cell','measure','scope','answer','replay','wide')
EDITS=(('scope',0,8),('answer',8,8),('ask',4,8),('cell',10,8),('measure',3,-8),('measure',7,-8))
def program(name,n,ctx=None):
    lines=['hia-asm.v2 hepta.hia.program.v9 '+name,
        f'fn {name}(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(begin)','block begin(*)']
    def emit(expr,t='i64'):
        ident='q'+str(len(lines))
        lines.append(f'  {ident}:{t} = {expr}')
        return ident
    const={}
    def val(k,t='i64'):
        if type(k)is str:return k
        if (k,t)not in const:const[k,t]=emit('const '+str(k),t)
        return const[k,t]
    def op(fn,a,b):return emit(f'int.{fn}.checked({val(a)},{val(b)})')
    def add(a,b):return op('add',a,b)
    def sub(a,b):return op('sub',a,b)
    def mul(a,b):return op('mul',a,b)
    def div(a,b):return op('div',a,b)
    def mod(a,b):return sub(a,mul(div(a,b),b))
    def comp(fn,a,b):return emit(f'compare.{fn}({val(a)},{val(b)})','bool')
    def ge(a,b):return comp('ge',a,b)
    def eq(a,b):return comp('eq',a,b)
    def bit(fn,a,b):return emit(f'bool.{fn}({a},{b})','bool')
    def both(a,*xs):
        for b in xs:a=bit('and',a,b)
        return a
    def pick(c,a,b):return emit(f'select({c},{val(a)},{val(b)})')
    def bounds(x,a,b):return both(ge(x,a),ge(b,x))
    def cast(x,t):return emit('int.cast('+x+') {"mode":"wrap"}',t)
    def load(i):return cast(emit('buffer.load.u64.le(a,'+val(8*i,'usize')+')','u64'),'i64')
    def save(i,x):
        v=cast(x,'u64');at=val(8*i,'usize')
        lines.append(f'  _ = buffer.store.u64.le(o,{at},{v})')
    def clip(x,q):return pick(ge(x,q),q,pick(ge(x,0),x,0))
    def checked(ranges):
        args=[load(i)for i in range(n)]
        ok=both(*(bounds(x,l,h)for x,(l,h)in zip(args,ranges,strict=True)))
        return ok,[pick(ok,x,0)for x in args]
    def c12(word):return add(add(13,mul(mod(add(div(word,2),88),128),25)),mod(word,2))
    def c7(word):
        i=mod(add(div(word,2),7),16);j=mod(add(div(word,32),4),8);e=mod(word,2)
        hot=both(eq(i,7),eq(j,4))
        y=add(mul(17,j),pick(eq(j,1),0,1))
        for t,k in ((4,1),(5,2),(6,3)):y=add(y,pick(ge(j,t),k,0))
        return pick(hot,sub(63,e),add(mul(8,i),pick(ge(i,8),7,0))),pick(hot,69,add(y,e))
    def one12(a,x,y,d):
        return clip(add(add(div(add(mul(a,x),2047),4095),y),d),4095)
    def two12(a,b,d1,d2):
        m=[(3515,580),(2590,502)]
        for t,e in ((1,d1),(0,d2)):a=one12(a,*[pick(b,r[t^1],r[t])for r in zip(*m)],e)
        return a
    if name=='scorebank':
        ok,(m,)=checked([(0,4095)])
        bits=[mod(div(m,1<<i),2)for i in range(12)]
        prior,child=ctx;out=[]
        for key in NAMES:
            v=0
            for b,w in zip(bits,prior[key],strict=True):
                if w:v=add(v,mul(b,w))
            out.append(v)
        for k,key in enumerate(NAMES):
            v=out[k]
            for j,(x,y)in enumerate(zip(prior[key],child[key],strict=True)):
                if y!=x:v=add(v,mul(bits[j],y-x))
            out.append(v)
    elif name=='sparsehistory':
        ok,(v,s,r)=checked([(0,3),(0,1),(0,1)])
        ok=both(ok,ge(add(1,mul(r,2)),v))
        out=[pick(eq(r,1),add(div(v,2),mul(2,s)),s)]
    elif name=='pulse12' or name=='peek12':
        ok,z=checked([(0,4095)]+([(0,1),(-1,1),(-1,1)]if n==4 else []))
        a=z[0];d=sub(a,13);i=div(pick(ge(d,0),d,0),25);e=sub(d,mul(i,25))
        word=add(mul(2,mod(add(i,40),128)),e)
        ok=both(ok,ge(127,i),bounds(e,0,1))
        out=[two12(a,eq(z[1],1),z[2],z[3])if n==4 else word]
    elif name=='regen12':
        ok,(a,)=checked([(0,4095)])
        hits=[];cand=[]
        for b in (0,1):
            pos=eq(b,1)
            i=0
            for step in (64,32,16,8,4,2,1):
                k=add(i,step)
                lo=two12(add(13,mul(25,k)),pos,-1,-1)
                i=pick(ge(a,lo),k,i)
            lo=two12(add(13,mul(25,i)),pos,-1,-1)
            hi=two12(add(14,mul(25,i)),pos,1,1)
            hits.append(bounds(a,lo,hi))
            cand.append(add(mod(add(i,40),128),128*b))
        ok=both(ok,eq(add(pick(hits[0],1,0),pick(hits[1],1,0)),1))
        word=pick(hits[0],cand[0],cand[1])
        out=[c12(word),word]
    elif name=='convert7':
        ok,(word,)=checked([(0,255)])
        out=c7(word)
    elif name=='convert12':
        ok,(word,)=checked([(0,255)])
        out=[c12(word)]
    elif name=='convert18':
        ok,(word,age)=checked([(0,255),(0,8)])
        # Restore a noiseless representative, using at most the last 8 writes.
        q=ctx['Q'];B,A=q>>1,ctx['cold']
        for i in range(8):
            s=eq(mod(div(word,1<<i),2),1)
            use=ge(age,8-i)
            ok=both(ok,bit('or',use,eq(mod(div(word,1<<i),2),0)))
            bm,am=B,A
            for t in (1,0):
                u,v,w,x,y=[pick(s,r[t^1],r[t])if r[0]!=r[1]else r[0]for r in zip(*ctx['mat'])]
                B=clip(add(div(add(add(mul(u,B),mul(v,A)),q//2),q),w),q)
                A=clip(add(div(add(mul(x,A),q//2),q),y),q)
            B=pick(use,B,bm);A=pick(use,A,am)
        out=[B,A]
    elif name=='peek18':
        u=ctx['Q'];half=u>>1;L=ctx['L'];H=ctx['H'];mat=ctx['mat']
        ok,(B,A)=checked([(0,u),(L,H)])
        # Preimage interval validation and decode from the old A alone.
        l=h=A;word=0
        for i in range(8):
            pos=ge(129219,l)
            word=add(mul(2,word),pick(pos,1,0))
            for t in (0,1):
                a,b=[pick(pos,r[t^1],r[t])for r in zip(mat[0][3:],mat[1][3:])]
                lo=sub(mul(sub(l,add(b,1)),u),half)
                hi=sub(mul(sub(add(h,2),b),u),half+1)
                ok=both(ok,ge(hi,0))
                l=div(add(pick(ge(lo,0),lo,0),sub(a,1)),a)
                h=div(pick(ge(hi,0),hi,0),a)
                h=pick(ge(h,u),u,h)
                if t==1:l,h=pick(ge(l,L),l,L),pick(ge(h,H),H,h)
                ok=both(ok,ge(h,l))
                l=pick(ge(l,u),u,l)
        out=[word]
    else:raise ValueError(name)
    for k,x in enumerate(out):save(k,pick(ok,x,0))
    save(len(out),pick(ok,0,1))
    done=val(0,'u32');lines+=['  ret('+done+')','end']
    return '\n'.join(lines)+'\n',len(out)
def build(deps,name,n,directory,ctx=None):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as hia
    src,m=program(name,n,ctx)
    obj=asm.assemble_program(src)
    code=hia.emit_program_machine(obj,foreign_buffer_exports=((name,4096),))
    need(code.implementation_sha256==COMPILER,'compiler')
    a,b=[Path(directory)/(name+x+'.so')for x in 'ab']
    for path in (a,b):hia.compile_program_machine(code,program=obj,output=path,linker='ld')
    need(a.read_bytes()==b.read_bytes(),'relink')
    f=getattr(C.CDLL(str(a.resolve())),name)
    f.argtypes=[C.c_void_p,C.c_size_t]*2
    f.restype=C.c_uint64
    ri,ro=struct.Struct('<'+'q'*n),struct.Struct('<'+'q'*(m+1))
    def run(*args):
        buf=ri.pack(*args);out=C.create_string_buffer(ro.size)
        need(f(buf,len(buf),out,ro.size)==0,'native')
        return ro.unpack(out.raw)
    return run,dict(elf=digest(a.read_bytes()),object=code.sha256,source=digest(src.encode()),
                    bytes=a.stat().st_size,core=obj.sha256,instructions=src.count(' = '))
