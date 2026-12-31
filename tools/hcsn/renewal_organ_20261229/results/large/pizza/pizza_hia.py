"""Run public HIA v9 scalar program from signed bit packets alone."""
from pathlib import Path
import sys,hashlib,json,functools
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from pizza_hia_gen import generate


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
        code=(ROOT/'pizza_executor.hepta').read_text('utf8')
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

    def details(self):
        return dict(program=self.program.sha256,logical_calls=self.calls,invocations=self.invoked,steps=self.steps)


def dispatch(engine,packets,spans):
    """Only render the HIA tape. The source spans are opaque payload."""
    from pizza_machine import HEAD,TAGS,WRAP
    status=0
    out=['(ORDER']
    current=None
    buffer=[]
    if len(packets)!=len(spans)or len(packets)>161:return None
    for w,payload in zip(packets,spans):
        if type(w)is not int or not 0<=w<65536:return None
        code=engine('step',status,w)
        status=code&31
        if status==16:return None
        if code>>21&1:
            buffer.extend(payload);continue
        out.extend([')']*((code>>5)&7))
        out.extend(buffer);buffer.clear()
        if code>>20&1:
            if payload:return None
            out.append(')')
            continue
        head=(code>>11)&3
        if code>>19&1:
            current=len(out);out.append('')
        if head:out[current]='('+HEAD[head]
        out.extend('('+WRAP[i]for i in (1,2)if ((code>>13)&i))
        tag=(code>>15)&15
        if tag:out.append('('+TAGS[tag])
        out.extend(payload)
        if tag:out.append(')')
        out.extend([')']*((code>>8)&7))
    return ' '.join(out)if status==8 else None


def batch(engine,rows,table):
    import numpy as np
    t=np.asarray(table)
    check(t.shape==(512,16)and t.dtype.kind in 'iuf','table')
    bits=np.packbits(t>0,axis=1,bitorder='big').copy().view('>u2').ravel()
    bad=(~np.isfinite(t)|(t==0)).any(1)
    bits[bad]=0
    result=[]
    for events in rows:
        if not events or len(events)>161:
            result.append(None);continue
        state=0;words=[];spans=[]
        for e,x in events:
            if type(e)is not int or not 0<=e<=15:raise ValueError('code')
            w=int(bits[16*state+e])
            state=w>>11
            words.append(w);spans.append(x)
        result.append(dispatch(engine,words,spans))
    return result
