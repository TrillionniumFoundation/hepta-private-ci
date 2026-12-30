"""Two fixed no-training alternatives to the original greedy interval cap."""
import argparse,importlib.util,random
import ctypes, hashlib,json,math,struct,tempfile,sys
from pathlib import Path
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def check(cond,reason='verification'):
    if not cond:raise ValueError(reason)
def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('pace_brier',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='2755fee2c1cf1f3753629aaae4ad214242d6536e88959bfdb738f9f20671814c'
FROZEN={"core":"1bf6e8c26fac1692096883a56f2751fecdf881fdd36209dea5ad905f85a64b46","object":"cf54eb369b862632d9f4ff95810c025363c576fbc17f48c611c35cb7a0a2c97f","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"dc01b111934b6c0a35018d9c99e7b1e5e6ee6a2f4697bf2652926e99317e9299","bytes":21912,"rebuilt_twice":True}
root=Path(__file__).resolve().parent
own=root/'history_interval.py'
check(sha(own.read_bytes())=='ca311632e435592179e29d58bb5e426654f91846857dadd810d0bafe4c8692c5')
spec=importlib.util.spec_from_file_location('hcsn_local_interval',own)
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
Q,S,H=base.Q,base.S,7

def weights(k,kind):
    limit=k//H
    a=Q-math.isqrt(S-limit)
    if a*(2*Q-a)>limit:
        a-=1
    check(0<=a<Q and a*(2*Q-a)<=limit<(a+1)*(2*Q-a-1))
    return limit,(Q if kind=='quota' else a)
def expected(p,c,b,k,l,a,q=Q):
    if not (0<=p<=q and 0<=c<=q and 0<=l<=k<=q*q and 0<=b<=k and 0<=a<=q):
        return 0,0,0,0,1
    offset=abs(c-p)*a//q
    target=p+offset if c>=p else p-offset
    z,_,_,u,_=base.reference(p,target,min(l,b),k,q)
    cost0=z*z-p*p
    cost1=(q-z)**2-(q-p)**2
    check(max(cost0,cost1)<=min(b,l))
    return z,min(k,b-cost0),min(k,b-cost1),u,0
class Projector:
    def __init__(self,dll):
        self.total=0
        self.traces=hashlib.sha256()
        self.call=None
        if dll:
            check(sha(dll.read_bytes())==FROZEN['elf'])
            self.so=ctypes.CDLL(str(dll.resolve()))
            self.call=self.so.pace_brier
            self.call.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
            self.call.restype=ctypes.c_uint64
    def apply(self,p,c,b,k,l,a):
        src=struct.pack('<6Q',p,c,b,k,l,a)
        oracle=expected(p,c,b,k,l,a)
        if self.call:
            buf=ctypes.create_string_buffer(src)
            out=ctypes.create_string_buffer(40)
            check(self.call(buf,48,out,40)==0 and buf.raw[:-1]==src)
            vals=struct.unpack('<5Q',out.raw)
            check(vals==oracle)
        else:vals=oracle
        self.total+=1
        self.traces.update(src+struct.pack('<5Q',*vals))
        return vals
    def predict(self,p,c,b,k):
        l,a=self.coeffs[k]
        result=self.apply(p,c,b,k,l,a)
        check(max(result[0]**2-p*p,(Q-result[0])**2-(Q-p)**2)<=k//H)
        if self.kind=='fraction' and b>=l:
            check(result[3]==abs(c-p)*a//Q)
        return result

def examine(cache,dll,bank):
    engine=Projector(dll)
    check(sha(bank)==sha((root/'pace_q24.bin').read_bytes()))
    rng=random.Random(88730)
    for n in range(4096):
        p,c=rng.randrange(Q+1),rng.randrange(Q+1)
        a=rng.randrange(Q+1)
        k=rng.randrange(S+1)
        b,l=rng.randrange(k+1),rng.randrange(k+1)
        engine.apply(p,c,b,k,l,a)
    for j in range(6):
        args=[Q,0,S,S,S,Q]
        args[j]=(1<<64)-1
        check(engine.apply(*args)==(0,0,0,0,1))
    for k in base.PLAN:
        for p,c in [(Q,0),(0,Q),(Q//2,Q),(Q,1),(0,0)]:
            for b in sorted({0,k,k//2}):
                check(engine.apply(p,c,b,k,k,Q)==base.reference(p,c,b,k))
    checks=engine.total
    traces,_=base.audit(base.load(cache))
    results={}
    table={}
    physical=list(struct.iter_unpack('<3Q',(root/'pace_q24.bin').read_bytes()))
    for i,name in enumerate(('quota','fraction')):
        coeffs={k:(l,a) for k,l,a in physical[7*i:7*(i+1)]}
        check(coeffs=={k:weights(k,name) for k in base.PLAN})
        table[name]=[list(x) for x in coeffs.items()]
        engine.kind=name
        engine.coeffs=coeffs
        results[name]=base.measure(engine,traces)
    return dict(weights=table,weight_bytes=len(bank),weight_sha256=sha(bank),
        script_sha256=sha(Path(__file__).read_bytes()),source_sha256=SRC,pinned_build=FROZEN,
        mode='compiled' if dll else 'reference',calls=engine.total,io_sha256=engine.traces.hexdigest(),
        sanity_calls=checks,actual_episodes=11*4*7,alternatives=11*4*7*128,
        alternative_intervals=11*4*7*128*28,results=results)
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('cache',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--deps',type=Path)
    cli.add_argument('--write-weights',action='store_true')
    a=cli.parse_args()
    bank=b''.join(struct.pack('<3Q',k,*weights(k,kind))for kind in ('quota','fraction') for k in base.PLAN)
    if a.write_weights:
        with a.out.open('xb') as out:
            out.write(bank)
        print(len(bank),sha(bank))
    else:
        with tempfile.TemporaryDirectory(dir=a.out.resolve().parent) as work:
            dll=None
            if a.deps:
                stamp,dll=build(a.deps,root/'pace_brier.hepta',Path(work))
                check(stamp==FROZEN)
            results=examine(a.cache,dll,bank)
        with a.out.open('x') as out:
            json.dump(results,out,indent=2,sort_keys=True)
            out.write('\n')
        print(results['mode'],results['calls'],results['io_sha256'])
