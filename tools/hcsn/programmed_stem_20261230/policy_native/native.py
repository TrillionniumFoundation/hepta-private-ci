"""Only the checked local compiler closure and freshly built HIA v9 kernels are loaded."""
import ctypes as C
from pathlib import Path
import hashlib,json,sys,tempfile,os,platform
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from emit import generate,TOOLS,TAG,MAX,LIMIT,INF
def ensure(c):
    if not c:raise ValueError('native program or argument check failed')
def sha(v):return hashlib.sha256(v).hexdigest()
PINS={'DEPENDENCIES.json':'d6ecf468c04549bd84317aa3c4704c6e490c1145746e41d26b6f6460e59ad7ad',
      'probe.py':'368e7154d0f027e7a6f65e5b1a042e5633f3322041801e33ac588ef3777a3c1a'}
def compiler(deps):
    a=ROOT.parent/'action_native'
    for n,v in PINS.items():ensure(sha((a/n).read_bytes())==v)
    spec=json.loads((a/'DEPENDENCIES.json').read_bytes())
    ensure(spec['commit']=='632c7a928a762b2de842fed56f4d658ad07ff675')
    expected={x['deployed'] for x in spec['files']}
    ensure('hepta/hia_agent_assembly.py' in expected)
    ensure(all(p.relative_to(deps).as_posix() in expected and not p.is_symlink()
               for p in (deps/'hepta').rglob('*') if p.is_file()))
    sys.path.insert(0,str(a))
    import probe
    p,n=probe.prepare(deps)
    from hepta import hia_agent_assembly
    return p,n,hia_agent_assembly
def build(deps,folder):
    ensure(__debug__ and platform.system()=='Linux' and platform.machine()=='x86_64' and sys.byteorder=='little')
    tempfile.tempdir=os.environ['TMPDIR']=str(folder)
    src=(ROOT/'policy.hepta').read_bytes()
    ensure(src==generate())
    p,n,asm=compiler(deps)
    v=asm.assemble_program(src.decode('ascii'))
    obj=n.emit_program_machine(v,foreign_buffer_exports=tuple((x,1<<20) for x in TOOLS))
    ensure(obj.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    target=folder/'policy.so'
    more=folder/'second.so'
    for path in (target,more):n.compile_program_machine(obj,program=v,output=path,linker='ld')
    ensure(target.read_bytes()==more.read_bytes())
    data=dict(source=sha(src),compiler=obj.implementation_sha256,core=v.sha256,object=obj.sha256,
              linked=sha(target.read_bytes()),bytes=len(target.read_bytes()),code=len(obj.text_bytes),
              bindings=PINS,target=obj.target,exports=list(TOOLS))
    if (ROOT/'BUILD.json').exists():ensure(data==json.loads((ROOT/'BUILD.json').read_bytes()))
    return target,data
U=C.c_uint64
class Kernel:
    def __init__(self,deps,tmp):
        path,self.build=build(Path(deps).resolve(),Path(tmp).resolve())
        self.lib=C.CDLL(str(path))
        for k in TOOLS:
            f=getattr(self.lib,k)
            f.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p,C.c_size_t]
            f.restype=U
    def invoke(self,name,args,size):
        ensure(name in TOOLS and type(size)==int and 0<size<131072 and 0<len(args)<131072)
        ensure(all(type(i)==int and 0<=i<1<<64 for i in args))
        x=(U*len(args))(*args)
        y=(U*size)()
        status=getattr(self.lib,name)(x,C.sizeof(x),y,C.sizeof(y))
        if status:return status,None
        return 0,list(y)
    def choose(self,cost,terminal,branches):
        ensure(len(branches)==30)
        status,out=self.invoke('choose',[cost,terminal,TAG,*branches],5)
        ensure(status==0)
        return tuple(out)
    def rewrite(self,current,expected,tokens,budget,rollback=False):
        ensure(len(current)==len(expected)==len(tokens)==128 and type(rollback)==bool)
        status,y=self.invoke('rewrite',[int(rollback),budget,*current,*expected,*tokens],258)
        if status==2:raise ValueError('fee cap')
        ensure(status==0)
        return dict(fee=y[0],changed=y[1],weights=y[2:130],restore=y[130:])
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir=ROOT) as w:
        k=Kernel(sys.argv[1],w)
        print(k.build,k.choose(2,TAG,[TAG,TAG]*15))
        print(k.rewrite([0]*128,[0]*128,[1<<20]*128,2048)['fee'])
