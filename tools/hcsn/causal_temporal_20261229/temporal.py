"""Build HIA v9 Q48 plus Q63 decay and exact signed Q61 state update locally."""
from hashlib import sha256
from pathlib import Path
import ctypes as ct
from struct import pack,unpack,iter_unpack
from importlib.util import module_from_spec, spec_from_file_location

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'causal_q48_20261229'
BRIDGE_SHA = 'f17ceedd70b72ee9b2eac91424d607433161d4e32fd01953bc0de61d00201c29'
STEP_SHA = '4c5e1dc1ab481cdb30ed234adbdd8b9e016a4ab23755430ead36410475018a15'
if sha256((BASE/'native.py').read_bytes()).hexdigest()!=BRIDGE_SHA:
    raise ValueError('bridge identity')
_spec = spec_from_file_location('_q48_bridge',BASE/'native.py')
_bridge = module_from_spec(_spec)
_spec.loader.exec_module(_bridge)
Native,HIA_SHA256,LENGTHS = _bridge.Native,_bridge.HIA_SHA256,_bridge.LENGTHS
SIZE,MASS,LIMIT = _bridge.SIZE,_bridge.MASS,_bridge.LIMIT
state,unpack_result,require = _bridge.state,_bridge.unpack_result,_bridge.require

RATES_SHA = '271d9a24978c062c6c64c2f820ef8b5fd2bbdff61215b774941b69ad5836a763'
Q = 1<<63
UNIT = 1<<61
COARSE = 1<<24
STEP = UNIT//COARSE
SHAPES = dict(LENGTHS,q48_advance=4832,q24_output=8)


def wire(states):
    require(len(states)==SIZE,'state shape')
    return b''.join(map(state,states))


def decoded(packet):
    require(len(packet)==3624,'state packet')
    values = []
    for s,h,l in iter_unpack('<3Q',packet):
        x = (h<<64)+l
        require(x<=LIMIT and s in (0,1) and not (s and x==0),'noncanonical state')
        values.append(-x if s else x)
    return values


class Bank(Native):
    def __init__(self,folder,rates,weights,*,frozen=True):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        raw = (BASE/'q48.hepta').read_bytes()
        part = (HERE/'transition.hepta').read_bytes()
        require(sha256(raw).hexdigest()==HIA_SHA256 and sha256(part).hexdigest()==STEP_SHA,'HIA identity')
        program = assemble_program(raw+part)
        exports = tuple((k,8192) for k in SHAPES)
        path = Path(folder)/'time.so'
        require(not path.exists(),'existing output')
        rec = build_core(program,path,backend='native',kind='shared',foreign_buffer_exports=exports)
        require(rec['ok'] and rec['artifact_sha256']==sha256(path.read_bytes()).hexdigest(),'native artifact')
        self.build = {k:rec[k] for k in ('core_sha256','artifact_sha256','artifact_bytes','machine_text_bytes',
                                         'object_sha256','implementation_sha256','exports','foreign_buffer_exports')}
        self.build.update(bridge_sha256=BRIDGE_SHA,step_sha256=STEP_SHA,aggregate_sha256=HIA_SHA256)
        self.lib = ct.CDLL(str(path.resolve()))
        self.calls = {}
        for name in SHAPES:
            fn = getattr(self.lib,name)
            fn.argtypes = ct.c_void_p,ct.c_uint64,ct.c_void_p,ct.c_uint64
            fn.restype = ct.c_uint64
            self.calls[name]=0
        require(len(rates)==len(weights)==SIZE,'rate or weight count')
        self.rates = pack('<151d',*rates)
        if frozen:
            require(sha256(self.rates).hexdigest()==RATES_SHA,'frozen rates')
        self.weights = self.compile(pack('<151d',*weights),frozen=frozen)
        self.q = unpack('<151Q',self.weights)
        self.build.update(rates_le_sha256=sha256(self.rates).hexdigest(),
                          weights_le_sha256=sha256(self.weights).hexdigest())

    def invoke(self,name,raw,out_length=None):
        return super().invoke(name,raw,SHAPES[name] if out_length is None else out_length)

    def advance(self,previous,dt,target,feedback=False):
        require(type(previous) is bytes and len(previous)==3624 and type(feedback) is bool,'state input')
        packet = pack('<Qd',int(feedback),dt)+state(target)+self.rates+previous
        result = self.checked('q48_advance',packet)
        return result[:3624],unpack('<151Q',result[3624:])

    def readout(self,packet):
        result = self.checked('q48_aggregate',self.weights+packet)
        q24 = int.from_bytes(self.checked('q24_output',result),'little',signed=True)
        acc,out = unpack_result(result)
        return acc,out,q24
