"""A bounded, link-by-link transfer from the expiry learner into temporal binding."""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from threading import RLock
import ctypes as ct
import math
import struct
import sys
import numpy as np

D = Path(__file__).resolve().parent
PINS = {
    'joint_noisy_hia/native.py':'cefcaa241e5aaeb6ecc7e91a920e25f37e12c0246a973d99a22b94b1a6314b18',
    'joint_noisy_owner/owner.py':'af722646601f131fd6ef67e9a31f81f3da1a933e7ce99cae5c914931a3a0e4e4',
    'joint_temporal/model.py':'d63c187fa42bcc141455ae4c2a52d103a95f8d49098d7001427823a551f333a1',
    'joint_temporal_hia/batch.py':'af0ee2a3390f71f506e3d3a25f1cb4082957f98e0579bbaef7f0418b0278f870'}
for f,identity in PINS.items():
    if sha256((D.parent/f).read_bytes()).hexdigest()!=identity:
        raise ValueError('source')
sys.path[:0]=[str(D.parent/a) for a in ('joint_noisy_owner','joint_temporal_hia')]
from owner import Owner,Kernel as PolicyKernel, Page, check, sha
from batch import Kernel as EventKernel, Engine, HEADER, STATE, EVENT, MAX, packet
from model import validate

CODE = '85b15022d70995c5c2deb781faf8a38798f48cef0a5c3a06b7eff4ed914c54dc'
FRAME = struct.Struct('<8sQ32s32sQQ')


class NeedReplay(ValueError):
    pass


class Kernel:
    def __init__(self,deps,folder):
        self.policy = PolicyKernel(deps,folder)
        self.events = EventKernel(deps,folder)
        from probe import prepare
        _,emitter = prepare(deps.resolve())
        from hepta import hia_agent_assembly
        source = (D/'migrate.hepta').read_bytes()
        check(sha(source)==CODE)
        core = hia_agent_assembly.assemble_program(source.decode())
        obj = emitter.emit_program_machine(core,foreign_buffer_exports=(('migrate',1<<20),))
        libs = [folder/'transfer.so',folder/'verify_transfer.so']
        for li in libs:
            emitter.compile_program_machine(obj,program=core,output=li,linker='ld')
        check(libs[0].read_bytes()==libs[1].read_bytes())
        self.identity = dict(core=core.sha256,source=CODE,machine=sha(obj.object_bytes),
                             elf=sha(libs[0].read_bytes()),object_bytes=len(obj.object_bytes))
        self.fn = ct.CDLL(str(libs[0].resolve())).migrate
        self.fn.argtypes = [ct.c_void_p,ct.c_size_t]*3
        self.fn.restype = ct.c_uint64

    def bridge(self,page,engine,ratio):
        check(type(page) is Page and type(engine) is Engine and type(ratio) is Fraction)
        n,d = ratio.numerator,ratio.denominator
        check(0 < n <= 4096 and 0 < d <= 4096)
        # Exercise the original strict state gate without changing the live reader.
        validate_state(engine)
        command = FRAME.pack(b'HXMIGR01',page.epoch,bytes.fromhex(page.version),
                             engine.identity,n,d)+engine.model+engine.state
        dest = ct.create_string_buffer(b'\xff'*1270,1270)
        code = self.fn(page.model,len(page.model),command,len(command),dest,len(dest))
        if code:
            if code not in (1,2) or any(dest.raw):
                raise RuntimeError('native trap or dirty rejection')
            if code == 2:
                raise NeedReplay('old age saturated before slowdown')
            raise ValueError('incomplete policy, invalid branch or scale')
        raw = dest.raw
        check(raw[:654]==engine.model[32:686])
        bits = np.unpackbits(np.frombuffer(raw[:750],'u1'),bitorder='little')
        return bits.tobytes(),raw[750:]


def validate_state(engine):
    cmd = packet(engine.state,[(0,0,0,0)])
    result = ct.create_string_buffer(STATE.size+8)
    check(engine.kernel.invoke(engine.model,cmd,result)==0)


def canonical(rate):
    check(type(rate) == Fraction and 0 < rate.numerator <= 4096 and rate.denominator <= 4096)
    return rate


def scale(events,rate):
    n,d = canonical(rate).as_integer_ratio()
    converted = []
    for c,g,r,dt in events:
        validate(c,g,r,dt)
        check(dt%d==0 and dt//d*n<=1000000)
        converted.append((c,g,r,dt//d*n))
    return converted


def audit_digest(events):
    # The caller supplies the independently retained digest, not a guessed deadline.
    digest = sha256()
    for c,g,r,t in events:
        validate(c,g,r,t)
        digest.update(EVENT.pack(c,g,r,0,t))
    return digest.hexdigest()


def run_all(engine,events,rate):
    for start in range(0,len(events),MAX):
        engine.run(scale(events[start:start+MAX],rate),first=start+1)
    return engine.state


def make_engine(kernel,raw):
    return Engine(kernel.events,np.frombuffer(raw,'u1'),expected=sha(raw))


@dataclass(frozen=True,eq=False)
class Plan:
    owner: Owner
    policy: Page
    generation: int
    base: bytes
    bits: bytes
    state: bytes
    rate: Fraction
    replayed: int
    undo: bool


class Timeline:
    """A single in-memory policy pointer, one previous program and no retained event log."""
    def __init__(self,kernel,observed_bits):
        self.kernel = kernel
        self._bits = observed_bits.tobytes()
        self._live = Engine(kernel.events,observed_bits)
        self.rate = Fraction(1)
        self.generation = 0
        self._draft = self._prior = None
        self._max = self._gcd = 0
        self._lock = RLock()

    def snapshot(self):
        with self._lock:
            return self._live.state

    def run(self,events,*,first=None):
        with self._lock:
            rows = tuple(events)
            result = self._live.run(scale(rows,self.rate),first=first)
            for *_,dt in rows:
                self._max = max(self._max,dt)
                self._gcd = math.gcd(self._gcd,dt)
            self._draft = None
            return result

    def prepare(self,owner,rate=Fraction(1),*,evidence=None,undo=False):
        # The binding owner is a trusted local capability. Only terminal policies are accepted.
        with self._lock:
            self._draft = None
            check(type(owner) is Owner and type(undo) is bool)
            if undo:
                check(self._prior is not None)
                old_payload,rate = self._prior
            canonical(rate)
            check(self._gcd%rate.denominator==0 and self._max*rate <= 1000000)
            source = owner.snapshot()
            replayed = 0
            try:
                decoded,body = self.kernel.bridge(source,self._live,rate/self.rate)
            except NeedReplay:
                if evidence is None:
                    raise
                events,expected = evidence
                events = tuple(tuple(x) for x in events)
                check(audit_digest(events)==expected)
                check(len(events)==STATE.unpack(self._live.state)[2])
                check(run_all(make_engine(self.kernel,self._bits),events,self.rate)==self._live.state)
                decoded,_ = self.kernel.bridge(source,self._live,Fraction(1))
                replayed = len(events)
            target = old_payload if undo else decoded
            after = make_engine(self.kernel,target)
            if replayed:
                run_all(after,events,rate)
            else:
                after.state = after.cold[:40]+body
            validate_state(after)
            self._draft = Plan(owner,source,self.generation,self._live.state,target,after.state,
                               rate,replayed,undo)
            return self._draft

    def commit(self,proposal):
        with self._lock:
            check(type(proposal) is Plan and proposal is self._draft)
            check(proposal.generation==self.generation and proposal.base==self._live.state)
            # Hold the owner's generation fence until this in-memory pointer has switched.
            with proposal.owner._transaction():
                check(proposal.policy is proposal.owner._page)
                after = make_engine(self.kernel,proposal.bits)
                after.state = proposal.state
                validate_state(after)
                self._prior = None if proposal.undo else (self._bits,self.rate)
                self._bits,self.rate,self._live = proposal.bits,proposal.rate,after
                self.generation += 1
                self._draft = None
                return self.generation
