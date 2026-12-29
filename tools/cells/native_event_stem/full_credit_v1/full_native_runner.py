"""Sealed machine-code loading and byte-only transport for complete reverse profiles."""
import ctypes,fcntl,hashlib,os,struct,time
from full_contract import *
from qualify import decode,encode


class NativeFull:
    def __init__(self,artifact,expected_sha256,scope):
        if scope not in ('heads','all'):raise ValueError('unknown reverse scope')
        raw=artifact.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected_sha256:raise ValueError('native artifact mismatch')
        self.fd=os.memfd_create('hcsn-full-credit',os.MFD_ALLOW_SEALING)
        try:
            remaining=memoryview(raw)
            while remaining:
                size=os.write(self.fd,remaining)
                if size<=0:raise OSError('short native artifact write')
                remaining=remaining[size:]
            fcntl.fcntl(self.fd,getattr(fcntl,'F_ADD_SEALS',1033),15)
            if fcntl.fcntl(self.fd,getattr(fcntl,'F_GET_SEALS',1034))!=15:raise RuntimeError('native artifact not sealed')
            self.lib=ctypes.CDLL(f'/proc/self/fd/{self.fd}')
            self.fn=getattr(self.lib,'event_head_credit' if scope=='heads' else 'event_full_credit')
            self.fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
            self.fn.restype=ctypes.c_uint64
        except BaseException:
            os.close(self.fd);self.fd=None;raise
        self.calls=0;self.scope=scope

    def call_raw(self,request,output_size=FULL_OUTPUT_WORDS*8):
        self.calls+=1
        inp=(ctypes.c_ubyte*len(request)).from_buffer_copy(request)
        out=(ctypes.c_ubyte*output_size).from_buffer_copy(b'\xa5'*output_size)
        cpu=time.process_time_ns();wall=time.perf_counter_ns()
        status=self.fn(inp,len(request),out,output_size)
        costs={'native_wall_ns':time.perf_counter_ns()-wall,'native_cpu_ns':time.process_time_ns()-cpu}
        if bytes(inp)!=request:raise AssertionError('read-only input mutated')
        return status,bytes(out),costs

    def close(self):
        if self.fd is not None:os.close(self.fd);self.fd=None


def full_request(parameters,rows,state,targets):
    if len(parameters)!=PARAMETERS or len(state)!=STATE_WORDS:raise ValueError('model/state shape mismatch')
    if len(rows)!=len(targets):raise ValueError('one target per event required')
    words=[FULL_VERSION,len(rows),D,L,INPUT,HEADS,PARAMETERS,40]+list(parameters)+list(state)
    for reset,features in rows:
        if len(features)!=INPUT:raise ValueError('feature shape mismatch')
        words.extend([reset]+list(features))
    for target in targets:
        if len(target)!=HEADS:raise ValueError('seven complete heads required')
        words.extend(target)
    return encode(words)


def decode_full(raw,n):
    words=struct.unpack('<'+'q'*FULL_OUTPUT_WORDS,raw)
    trace,state=decode(raw[:OUTPUT_WORDS*8],n)
    return {'trace':trace,'state':state,'gradient':list(words[FULL_GRAD_START:INITIAL_ADJOINT_START]),
            'initial_adjoint':list(words[INITIAL_ADJOINT_START:INPUT_ADJOINT_START]),
            'input_adjoint':[list(words[INPUT_ADJOINT_START+t*INPUT:INPUT_ADJOINT_START+(t+1)*INPUT]) for t in range(n)],
            'loss':words[FULL_LOSS_AT],'words':words}
