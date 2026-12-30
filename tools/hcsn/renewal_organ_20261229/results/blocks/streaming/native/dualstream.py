"""HIA v9 native five-beat streaming frame. Python packs inputs and audits the machine."""
import ctypes as C
from pathlib import Path
from hashlib import sha256
from struct import Struct
import json,sys,subprocess,tempfile,random,time
HERE=Path(__file__).resolve().parent
PIN='f6de2650c1841280dcc09427e785b3736d6f05f051db6dd3cb0ab828281166b0'
HEADS={'B':('dualstream.hepta',PIN),
 'A':('dualstream_a.hepta','bd5384d6d7c00b83c25f279785e3a970217b5aa3b5c48660c792c0a46b04f3b3'),
 'pair':('dualstream_pair.hepta','41cbd27b51f7d3818e1afd7dcda04291f68e4e0e6e46410ba20f1a9517171388')}
IN,OUT=Struct('<485q'),Struct('<84q')
INITIAL=((48,253),)*40
ZERO=((0,)*10,)*40
def digest(b):return sha256(b).hexdigest()
def check(x,why):
    if not x:raise ValueError(why)
def build(deps,target,head='B'):
    name,pin=HEADS[head]
    src=(HERE/name).read_bytes()
    check(digest(src)==pin,'source pin')
    sys.path.insert(0,str(Path(deps).resolve()))
    from hepta import hia_agent_assembly as asm,hia_program_native as nat
    pr=asm.assemble_program(src.decode('ascii'))
    obj=nat.emit_program_machine(pr,foreign_buffer_exports=(('streamframe',4096),))
    target=Path(target).resolve()
    check(not target.exists(),'new build path required')
    with tempfile.TemporaryDirectory(dir=target.parent)as t:
        names=[Path(t)/(k+'.so')for k in 'ab']
        for f in names:nat.compile_program_machine(obj,program=pr,output=f,linker='ld')
        b=names[0].read_bytes()
        check(b==names[1].read_bytes(),'nonidentical links')
        with target.open('xb')as fp:fp.write(b)
    return dict(source=pin,head=head,core=pr.sha256,object=obj.sha256,compiler=obj.implementation_sha256,
        linker=subprocess.check_output(['ld','--version'],text=True).splitlines()[0],
        elf=digest(b),relinked_identically=True,input_bytes=IN.size,output_bytes=OUT.size)
def valid(v,a,b):return type(v)is int and a<=v<=b
def wire(words,version,state,noise,noise_limit=1):
    if noise is None:noise=ZERO
    check(valid(version,0,1) and len(words)==4 and all(valid(x,0,1023)for x in words),'frame')
    check(len(state)==len(noise)==40,'lanes')
    rows=[]
    for old,delta in zip(state,noise):
        check(len(old)==2 and all(valid(x,0,255)for x in old),'state')
        check(len(delta)==10 and all(valid(x,-noise_limit,noise_limit)for x in delta),'noise')
        rows.extend(old);rows.extend(delta)
    return IN.pack(*words,version,*rows)
class Kernel:
    def __init__(self,so,expected,head='B'):
        self.max_delta={'B':1,'A':2,'pair':3}[head]
        so=Path(so).resolve()
        check(digest(so.read_bytes())==expected,'elf')
        f=C.CDLL(str(so)).streamframe
        f.argtypes=[C.c_void_p,C.c_size_t]*2;f.restype=C.c_uint64
        self._fn=f
    def frame(self,words,version,state=INITIAL,noise=None):
        data=wire(words,version,state,noise,self.max_delta)
        src=C.create_string_buffer(data,IN.size);dst=C.create_string_buffer(OUT.size)
        check(self._fn(src,IN.size,dst,OUT.size)==0,'native status')
        y=OUT.unpack(dst.raw)
        check(all(0<=n<=1023 for n in y[:4])and all(0<=n<=255 for n in y[4:]),'native output domain')
        return y[:4],tuple(zip(y[4::2],y[5::2]))
class Stream:
    def __init__(self,kernel):
        self.kernel=kernel
        self.state=INITIAL
    def step(self,words,version,noise=None):
        out,state=self.kernel.frame(words,version,self.state,noise)
        self.state=state
        return out,state
def reference(words,version,state,noise):
    m=(((172,0,16,196,59),(172,14,49,116,46)),((134,0,23,166,89),(134,16,73,70,62)))
    vals=list(state)
    for t in range(5):
        for i,(b,a)in enumerate(vals):
            k,j=divmod(i,10)
            fire=t==k and bool((words[k]>>j)&1)
            u,v,w,x,y=m[version if t==0 else 0][fire]
            nb=(u*b+v*a+255*w+127)//255
            na=(x*a+255*y+127)//255
            clamp=lambda x:max(0,min(255,x))
            vals[i]=(clamp(nb+noise[i][2*t]),clamp(na+noise[i][2*t+1]))
    out=[0]*4
    for i,(b,a)in enumerate(vals):
        k,j=divmod(i,10)
        if b>=(58 if version else (55,57,61,67)[k]):out[k]|=1<<j
    return tuple(out),tuple(vals)
def verify(kernel):
    rng=random.Random(0x20261229)
    groups={}
    coverage=[set()for _ in range(4)]
    switch={k:0 for k in ('00','01','10','11')}
    for tag in ('old','new','alternate','noisy','boundary'):
        eng=Stream(kernel);ref=INITIAL;h=sha256();past=None;resets=0
        misses=0;elapsed=0
        for n in range(1024):
            if tag=='boundary':
                # Independent stress tests of the numerical ABI, outside the reachability claim.
                ref=tuple((rng.randrange(256),rng.randrange(256))for _ in range(40))
                eng.state=ref
            words=(n,(n+719)&1023,(n*11+19)&1023,1023-n)
            v={'old':0,'new':1,'alternate':n&1}.get(tag,rng.randrange(2))
            if past!=None:switch[str(past)+str(v)]+=1
            past=v
            if tag in ('noisy','boundary'):
                if n%4<2:d=(((-1 if n%4==0 else 1),)*10,)*40
                else:d=tuple(tuple(rng.randrange(-1,2)for _ in range(10))for _ in range(40))
            else:d=ZERO
            expected,ref=reference(words,v,ref,d)
            start=time.perf_counter_ns()
            actual,state=eng.step(words,v,d)
            elapsed+=time.perf_counter_ns()-start
            check((expected,ref)==(actual,state),'native mismatch')
            misses+=int(actual!=words)
            if tag!='boundary':
                check(actual==words,'retention')
                for k,w in enumerate(words):coverage[k].add(w)
            if n%64==1:resets+=int(state!=reference(words,v,INITIAL,d)[1])
            h.update(OUT.pack(*actual,*(t for row in state for t in row)))
        groups[tag]=dict(frames=n+1,output_differs_input=misses,digest=h.hexdigest(),
           differs_from_reset_in_16_samples=resets,host_plus_native_ns=elapsed)
    check(all(len(s)==1024 for s in coverage)and min(switch.values())>0,'coverage')
    bad=0
    for badwords,ver,state,delta in [
      ((1024,0,0,0),1,INITIAL,ZERO),((0,0,0,0),2,INITIAL,ZERO),
      ((0,0,0,0),1,((256,253),)*40,ZERO),((0,0,0,0),1,INITIAL,((2,)*10,)*40)]:
        try:kernel.frame(badwords,ver,state,delta)
        except ValueError:bad+=1
    check(bad==4,'input guard')
    src=C.create_string_buffer(wire((23,30,763,1023),1,INITIAL,ZERO),IN.size)
    dst=C.create_string_buffer(OUT.size)
    start=time.perf_counter_ns()
    for _ in range(20000):check(kernel._fn(src,IN.size,dst,OUT.size)==0,'loop')
    elapsed=time.perf_counter_ns()-start
    return dict(groups=groups,pairs=switch,rejections=bad,native_abi_repeated_fixed_state_ns=elapsed,bench_frames=20000,
                every_word=[len(s)for s in coverage],python=sys.version.split()[0])
def main():
    target=Path(sys.argv[2]);pin=build(sys.argv[1],target)
    print(json.dumps(dict(build=pin,check=verify(Kernel(target,pin['elf']))),sort_keys=True,indent=1))
if __name__=='__main__':main()
