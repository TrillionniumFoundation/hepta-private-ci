"""HIA v9 epoch gate paired with frozen temporal, policy and migration programs."""
from pathlib import Path
import ctypes as ct
from fractions import Fraction
from hashlib import sha256
import struct
import sys
import numpy as np

D = Path(__file__).resolve().parent
E = D.parent
SOURCE = 'feac3f18f3887da4eb3db228114017dd7d6f4a208c2f0069a444c0c47f471945'
PINS = {
    "joint_clock_write/anchors.py": "a9e30861956ab6207cc33d46000ff3439104fb56b5d6ce76a8b03fcac2a74dab",
    "joint_clock_write/AUTH.json": "77c5a97a4ce7b2008b98b2e8007ecff955c0a9728ff84e418a8e25595b577351",
    "joint_clock_bridge/bridge.py": "d93f32f7568f5a4104768d703c74bf956c47ccb6768b2c1662066f6b771124ce",
    "joint_clock_bridge/evaluate.py": "e892d3967f727d583a28ca4cfbcd458ad98b3ef91f65190d3eca4ca6d2c7fea2"
}
for f,identity in PINS.items():
    if sha256((E/f).read_bytes()).hexdigest()!=identity:
        raise ValueError('inconsistent source '+f)
sys.path[:0] = [str(E/'joint_clock_write'),str(E/'joint_clock_bridge')]
from anchors import roster, PROGRAM, POLICY, proposal, check, digest, START, END
from bridge import Kernel, Engine, Page, STATE, validate_state
from batch import EVENT
from model import validate
from evaluate import train, durations
from owner import Owner

TOKEN = struct.Struct('<8s16sQQQ32s')
CMD = struct.Struct('<QQ')
NEXT = struct.Struct('<QQQ')
MAGIC = b'HXEPOC01'
MAX_EPOCH = (1<<63)-1
MAX_SEQ = (1<<32)-1
TAGS = ('parent','learned','resident')
EDITIONS = roster()['editions']


class Gate:
    def __init__(self,deps,build):
        from probe import prepare
        _,emitter = prepare(deps.resolve())
        from hepta import hia_agent_assembly
        source = (D/'epoch.hepta').read_bytes()
        check(digest(source)==SOURCE,'source')
        core = hia_agent_assembly.assemble_program(source.decode())
        obj = emitter.emit_program_machine(core,foreign_buffer_exports=(('epoch',1<<20),))
        libs = [build/'epoch.so',build/'epoch_repeat.so']
        for path in libs:
            emitter.compile_program_machine(obj,program=core,output=path,linker='ld')
        check(libs[0].read_bytes()==libs[1].read_bytes(),'non-reproducible local compile')
        self.info = dict(source=SOURCE,core=core.sha256,machine=digest(obj.object_bytes),
                         object_bytes=len(obj.object_bytes))
        self.fn = ct.CDLL(str(libs[0].resolve())).epoch
        self.fn.argtypes = [ct.c_void_p,ct.c_size_t]*3
        self.fn.restype = ct.c_uint64

    def invoke(self,live,request):
        check(type(live) is bytes and type(request) is bytes,'bytes')
        out = ct.create_string_buffer(b'\xff'*NEXT.size,NEXT.size)
        code = self.fn(live,len(live),request,len(request),out,len(out))
        if code:
            if code!=1 or any(out.raw):
                raise RuntimeError('native trap or partial rejection')
            raise ValueError('stale or illegal request')
        return NEXT.unpack(out.raw)


def request(token,action,events=()):
    check(type(token) is bytes and len(token)==TOKEN.size and
          type(action) is int and 0<=action<=4,'command')
    check(type(events) in (list,tuple) and len(events)<=4096,'batch')
    check(all(type(e) in (list,tuple) and len(e)==4 for e in events),'rows')
    frozen = tuple(tuple(e) for e in events)
    message = token+CMD.pack(action,len(frozen))
    receipt = sha256(message)
    for c,t,r,dt in frozen:
        validate(c,t,r,dt)
        receipt.update(EVENT.pack(c,t,r,0,dt))
    return message,receipt.digest(),frozen


def live_token(domain,epoch,frame):
    check(type(domain) is bytes and len(domain)==16 and type(epoch) is int and
          0<=epoch<=MAX_EPOCH and type(frame) is bytes and len(frame)==STATE.size,'slot')
    _,model,seq,*_ = STATE.unpack(frame)
    tag = TAGS.index(next((k for k in TAGS if PROGRAM[k]==model.hex()),None))
    mark = sha256(bytes.fromhex(EDITIONS[TAGS[tag]]['image'])+frame).digest()
    return TOKEN.pack(MAGIC,domain,epoch,seq,tag,mark)


class Runtime:
    def __init__(self,work,build,disk=False):
        self.kernel = Kernel(work/'deps',build)
        self.gate = Gate(work/'deps',build)
        parent = (work/'binding/events.u8').read_bytes()
        self.weights = [parent]
        self.pages = [None]
        seed = (work/'expiry/robust0.u8').read_bytes()
        limits = np.random.default_rng(103183).permutation(np.tile(np.arange(16),2)).tolist()
        self.info = dict(gate=self.gate.info,feedback={},disk=disk)
        k = self.kernel
        self.info['existing_cores'] = [x.identity['core'] for x in (k.policy,k.events,k)]
        original = self.engine(0)
        for arm in ('one','resident','honest','two'):
            if arm=='resident':
                page = Page(k.policy,(work/'expiry/robust8.u8').read_bytes(),13,POLICY['resident'])
                detail = {}
            else:
                with Owner(build/(arm+'.db'),k.policy,seed=seed) as owner:
                    record = train(owner,limits,arm)
                    page = owner.snapshot()
                    detail = dict(queries=record['queries'],flips=record['errors'])
            bits,body = k.bridge(page,original,Fraction(1))
            check(body==original.state[40:],'migration changed data')
            if arm!='resident':
                detail['wrong'] = sum(x!=y for x,y in zip(limits,durations(bits),strict=True))
            detail['payload'] = digest(bits)
            if arm in ('one','resident'):
                name = TAGS[len(self.weights)]
                proposal(name,bits,page.raw)
                self.weights.append(bits)
                self.pages.append(page)
            elif arm=='honest':
                check(bits==self.weights[1] and page.digest!=POLICY['learned'],'control')
            else:
                check(detail['wrong']==32 and digest(bits) not in PROGRAM.values(),'double fault')
            self.info['feedback'][arm] = detail
        if disk:
            folder = E/'joint_clock_write/.local'
            for index,name in enumerate(TAGS):
                row = EDITIONS[name]
                check(digest((folder/(name+'34.f32')).read_bytes())==row['matrix'],'wrong F32')
                raw = (folder/(name+'34.u8')).read_bytes()
                check(digest(raw)==row['page'] and raw[START:END]==self.weights[index],'wrong disk page')
                self.weights[index] = raw[START:END]

    def engine(self,index):
        bits = np.frombuffer(self.weights[index],'u1')
        return Engine(self.kernel.events,bits,expected=PROGRAM[TAGS[index]])

    def shadow(self,e,index):
        # The old validator issues a throw-away query. Sequence MAX has no next
        # sequence. Validate using the same model and slots, one earlier ordinal.
        if STATE.unpack(e.state)[2]!=MAX_SEQ:
            return e
        view = self.engine(index)
        view.state = e.state[:40]+struct.pack('<Q',MAX_SEQ-1)+e.state[48:]
        return view

    def validate(self,frame,index):
        e = self.engine(index)
        e.state = frame
        validate_state(self.shadow(e,index))
        return e

    def apply(self,live,frame,message,events):
        epoch,seq,new = self.gate.invoke(live,message)
        old = TOKEN.unpack(live)[4]
        e = self.validate(frame,old)
        action,amount = CMD.unpack(message[TOKEN.size:])
        check(amount==len(events),'payload')
        result = None
        if action==0:
            result = e.run(events)
        elif action<4:
            source = old or new
            staged = self.shadow(e,old)
            bits,body = self.kernel.bridge(self.pages[source],staged,Fraction(1))
            check(bits==self.weights[source] and body==staged.state[40:],'wrong source')
            e = self.engine(new)
            e.state = e.cold[:40]+struct.pack('<Q',seq)+body[8:]
            validate_state(self.shadow(e,new))
        check(STATE.unpack(e.state)[2]==seq and e.identity.hex()==PROGRAM[TAGS[new]],'incorrect next state')
        return epoch,e.state,result
