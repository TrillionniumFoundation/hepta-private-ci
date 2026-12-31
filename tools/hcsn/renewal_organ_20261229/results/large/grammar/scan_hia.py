"""Run public HIA v9 scalar program from signed bit packets alone."""
from pathlib import Path
import sys,hashlib,json,functools
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from scan_hia_gen import generate


def check(q,label):
    if not q:raise ValueError(label)


def require(deps):
    manifest=json.loads((ROOT/'compiler.json').read_bytes())
    check(manifest['repository']=='TrillionniumFoundation/Hepta'and manifest['commit']=='632c7a928a762b2de842fed56f4d658ad07ff675','compiler source')
    for name,oid in manifest['files'].items():
        b=(deps/name).read_bytes()
        check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid,name)
    sys.path.insert(0,str(deps))


class Engine:
    """Invocation cache keyed by machine operands, never by full utterance or label."""
    def __init__(self,deps,cache=True):
        deps=Path(deps).resolve()
        require(deps)
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine,execute_program
        code=(ROOT/'scan_executor.hepta').read_text('utf8')
        check(code==generate(),'HIA source')
        self.program=assemble_program(code)
        self.public=execute_program
        self.machine=_Machine
        self.steps=self.calls=self.invoked=0
        self.reset()
        self.ask=functools.lru_cache(maxsize=100000)(self._ask)if cache else self._ask
        for key,module in sys.modules.copy().items():
            if key.startswith('hepta.'):check(Path(module.__file__).resolve().is_relative_to(deps),'foreign module')

    def reset(self):
        self.vm=self.machine(self.program,1_000_000,4096,None,256)
    def _ask(self,name,*args):
        if self.vm.steps>999000:self.reset()
        self.invoked+=1
        old=self.vm.steps
        value=self.vm.invoke(self.vm.functions[name],args)[0]
        self.steps+=self.vm.steps-old
        return value

    def __call__(self,name,*args):
        self.calls+=1
        return self.ask(name,*args)

    def run(self,packets):
        state=0
        for j,packet in enumerate(packets):
            if j>=10 or type(packet)is not int or not 0<=packet<1<<64:return None
            state=self('step',state,packet)
        codes=self('finish',state)
        if codes==0:return None
        out=[]
        for fragment in (codes&65535,codes>>16):
            for k in range(25):
                x=self('item',fragment,k)
                if not x:break
                if x>6 or k==24:return None
                out.append(x)
        return tuple(out)if out else None

    def details(self):
        return dict(program=self.program.sha256,logical=self.calls,invocations=self.invoked,steps=self.steps)
