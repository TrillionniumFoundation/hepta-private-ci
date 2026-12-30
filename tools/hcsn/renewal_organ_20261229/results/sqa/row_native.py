"""Generate and compile the two-pulse row cell. No labels or strings reach the native kernel."""
from pathlib import Path
from hashlib import sha256
from struct import Struct
from tempfile import TemporaryDirectory
import ctypes as C,json,subprocess,sys
HERE=Path(__file__).resolve().parent
COMPILER='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
def need(ok,s):
    if not ok:raise ValueError(s)
def sha(b):return sha256(b).hexdigest()
def target():
    t=json.loads((HERE/'row_clock.json').read_bytes())
    p=t['selected']
    need((p['Q'],p['z'],p['depth'],p['r'],p['L'],p['H'],t['threshold'])==
         (262143,-18,8,1,117358,147032,129219),'configuration')
    return p,t['threshold']
def assemble(checked=True):
    p,ceil=target()
    out=['hia-asm.v2 hepta.hia.program.v9 rowclock',
         'fn rowclock(a:readbuf,o:mutbuf) -> (u32) effects(read,write,trap) entry(begin)','block begin(*)']
    cache={}
    def make(text,typ='i64'):
        v='v'+str(len(out));out.append(f'  {v}:{typ} = {text}');return v
    def val(x,t='i64'):
        if type(x)is str:return x
        if (x,t)not in cache:cache[x,t]=make('const '+str(x),t)
        return cache[x,t]
    def op(k,a,b):return make(f'int.{k}.checked({val(a)},{val(b)})')
    def mul(a,b):return op('mul',a,b)
    def add(a,b):return op('add',a,b)
    def sub(a,b):return op('sub',a,b)
    def div(a,b):return op('div',a,b)
    def ge(x,y):return make(f'compare.ge({val(x)},{val(y)})','bool')
    def pick(bit,a,b):return make(f'select({bit},{val(a)},{val(b)})')
    def mx(x,y):return pick(ge(x,y),x,y)
    def mn(x,y):return pick(ge(x,y),y,x)
    def both(a,b):return make(f'bool.and({a},{b})','bool')
    def cast(x,t):return make('int.cast('+x+') {"mode":"wrap"}',t)
    def get(i):return cast(make('buffer.load.u64.le(a,'+val(8*i,'usize')+')','u64'),'i64')
    def save(i,x):
        b=cast(x,'u64');off=val(8*i,'usize')
        out.append(f'  _ = buffer.store.u64.le(o,{off},{b})')
    q=p['Q'];half=q//2;L,H=p['L'],p['H']
    args=[get(i)for i in range(7)]
    B,A,s,b1,a1,b2,a2=args
    ok=ge(1,0)
    for x,(low,high)in zip(args,[(0,q),(L,H),(0,1)]+[(-1,1)]*4,strict=True):
        ok=both(ok,both(ge(x,low),ge(high,x)))
    # Limit raw data before arithmetic even on the rejected path.
    B=pick(ok,B,0);A=pick(ok,A,L)
    x=ge(s,1)
    cold,pulse=p['mat']
    if checked:
        # Invert the exact rounded recurrence on the old A. The preimage of
        # each closed integer interval is another interval, possibly empty.
        l=h=A
        for j in range(8):
            pos=ge(ceil,l)
            for it in (1,0):
                v,t=(pulse,cold)if it else (cold,pulse)
                a=pick(pos,v[3],t[3]);b=pick(pos,v[4],t[4])
                n=sub(mul(sub(l,add(b,1)),q),half)
                m=sub(mul(sub(add(h,2),b),q),half+1)
                ok=both(ok,ge(m,0))
                l=div(add(mx(0,n),sub(a,1)),a)
                h=mn(q,div(mx(0,m),a))
                if it==0:l,h=mx(l,L),mn(h,H)
                ok=both(ok,ge(h,l))
                l=mn(l,q)
    for j,(bb,aa) in enumerate([(b1,a1),(b2,a2)]):
        w=[pick(x,l,r)if not j else pick(x,r,l)for l,r in zip(cold,pulse,strict=True)]
        t=add(mul(w[0],B),mul(w[1],A))
        B=add(add(div(add(t,half),q),w[2]),pick(ok,bb,0))
        B=mn(q,mx(0,B))
        A=add(add(div(add(mul(w[3],A),half),q),w[4]),pick(ok,aa,0))
        A=mn(q,mx(0,A))
    # Decode the new suffix from its final A. No intermediate input or bit array.
    u=A;word=val(0)
    for j in range(8):
        positive=ge(ceil,u)
        word=add(add(word,word),pick(positive,1,0))
        for it in (1,0):
            v,t=(pulse,cold)if it else (cold,pulse)
            a=pick(positive,v[3],t[3]);b=pick(positive,v[4],t[4])
            n=sub(mul(sub(u,add(b,1)),q),half)
            u=div(add(mx(0,n),sub(a,1)),a)
        u=mx(L,u)
    for j,v in enumerate([B,A,word]):save(j,pick(ok,v,0))
    save(3,pick(ok,0,1))
    success=val(0,'u32')
    out+=['  ret('+success+')','end']
    return '\n'.join(out)+'\n'
def build(deps,dest,checked=True):
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as hia
    raw=assemble(checked)
    if checked:need(raw.encode()==(HERE/'row_clock.hepta').read_bytes(),'source')
    p=asm.assemble_program(raw)
    m=hia.emit_program_machine(p,foreign_buffer_exports=(('rowclock',4096),))
    need(m.implementation_sha256==COMPILER,'compiler')
    a,b=[Path(dest)/(name+'.so')for name in ('one','two')]
    for f in (a,b):hia.compile_program_machine(m,program=p,output=f,linker='ld')
    need(a.read_bytes()==b.read_bytes(),'link')
    fn=C.CDLL(str(a.resolve())).rowclock
    fn.argtypes=[C.c_void_p,C.c_size_t]*2
    fn.restype=C.c_uint64
    return fn,dict(compiler=COMPILER,source=sha(raw.encode()),core=p.sha256,object=m.sha256,
                  elf=sha(a.read_bytes()),size=a.stat().st_size,linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0])
IN=Struct('<7q');OUT=Struct('<4q')
def invoke(fn,args):
    i=IN.pack(*args);o=C.create_string_buffer(OUT.size)
    need(fn(i,len(i),o,len(o))==0,'status')
    return OUT.unpack(o.raw)
def reference(p,q,b,a,bit,f,g,h,k):
    for x,u,v in [(1-bit,f,g),(bit,h,k)]:
        j,l,m,n,r=p['mat'][x]
        b,a=(min(q,max(0,(2*t+q)//(2*q)+e))for t,e in ((b*j+a*l+m*q,u),(a*n+r*q,v)))
    return b,a
def examine(deps,checked=True):
    from collections import Counter
    p,ceil=target();q=p['Q']
    with TemporaryDirectory()as t:
        fn,info=build(deps,t,checked)
        data=sha256();stat=Counter()
        def check(args,idx):
            b,a=reference(p,q,*args)
            cell=(idx>>1)+(128*args[2]);lo,hi=p['rows'][cell]
            z=invoke(fn,args)
            need(z==(b,a,cell,0) and lo<=a<=hi,'transition')
            data.update(IN.pack(*args)+OUT.pack(*z))
            return z
        valid={}
        for idx,(l,h)in enumerate(p['rows']):
            for a in range(l,h+1):
                need(a not in valid,'ambiguous');valid[a]=idx
                for bit in range(2):
                    for e in range(-1,2):
                        for f in range(-1,2):
                            args=(q*bit,a,bit,-e,e,-f,f)
                            check(args,idx);stat['transitions']+=1
        stat['addresses']=len(valid)
        r=19021
        def draw():
            nonlocal r
            r=(r*1664525+1013904223)&0xffffffff
            return r>>4
        b,a=q//2,p['cold']
        word=0
        for i in range(65536):
            s=draw()>>27
            args=(b,a,s,*(draw()%3-1 for j in range(4)))
            b,a,k,fail=check(args,word)
            word=word//2+(128 if s else 0)
            need(k==word==valid[a],'stream')
            stat['continuous']+=1
        for i,(l,h)in enumerate([(0,q),(p['L'],p['H']),(0,1)]+[(-1,1)]*4):
            for u in [l-1,h+1,-2**63,2**63-1]:
                args=[0,p['cold'],0,0,0,0,0];args[i]=u
                need(invoke(fn,args)==(0,0,0,1),'refuse')
                stat['refused']+=1
        # Exhaust the enclosing interval including every gap in the prefix code.
        for a in range(p['L'],p['H']+1):
            if a not in valid:
                z=invoke(fn,(0,a,0,0,0,0,0))
                stat['invalid_in_box']+=1
                if checked:need(z==(0,0,0,1),'hole')
                stat['accepted_in_gap']+=int(z[-1]==0)
                stat['successor_in_band']+=int(z[1]in valid)
        return dict(system=sys.version.split()[0],build=info,counts=stat,stream_io=data.hexdigest())
if __name__=='__main__':
    a,b=examine(sys.argv[1],False),examine(sys.argv[1],True)
    need(a['stream_io']==b['stream_io'],'changed valid stream')
    print(json.dumps(dict(raw=a,checked=b),sort_keys=True,indent=1))
