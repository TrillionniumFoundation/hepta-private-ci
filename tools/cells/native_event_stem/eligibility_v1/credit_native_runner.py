"""Byte-only native transport with bound same-parameter continuation metadata."""
from dataclasses import dataclass
import hashlib
import struct
from contract import *
from qualify import Native,decode,encode


def sha(data):return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Continuation:
    profile: str
    artifact_sha256: str
    parameters_sha256: str
    checkpoint_sha256: str
    state: tuple
    eligibility: tuple


class NativeCredit:
    def __init__(self,artifact,expected_sha256):
        self.native=Native(artifact,expected_sha256)
        self.artifact_sha256=expected_sha256
        self.native.fn=self.native.lib.event_credit
        import ctypes
        self.native.fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        self.native.fn.restype=ctypes.c_uint64
        self.calls=0

    def request(self,parameters,rows,state,targets,continuation=None):
        identity=sha(encode(parameters))
        if continuation is None:eligibility=[0]*ELIGIBILITY
        else:
            if (continuation.profile!=CREDIT_PROFILE or
                continuation.artifact_sha256!=self.artifact_sha256 or
                continuation.parameters_sha256!=identity or
                continuation.state!=tuple(state) or
                continuation.checkpoint_sha256!=sha(encode(continuation.state)+encode(continuation.eligibility))):
                raise ValueError('continuation identity or primal checkpoint mismatch')
            eligibility=list(continuation.eligibility)
        if len(targets)!=len(rows) or any(len(x)!=HEADS for x in targets):
            raise ValueError('one complete seven-head target required per event')
        words=[CREDIT_VERSION,len(rows),D,L,INPUT,HEADS,PARAMETERS,40]+list(parameters)+list(state)
        for reset,features in rows:words.extend([reset]+list(features))
        words.extend(eligibility)
        for target in targets:words.extend(target)
        return encode(words),eligibility

    def call_raw(self,request,output_bytes=CREDIT_OUTPUT_WORDS*8):
        self.calls+=1
        return self.native.call(request,output_bytes)

    def decode(self,output,n,parameters):
        words=struct.unpack('<'+'q'*CREDIT_OUTPUT_WORDS,output)
        trace,state=decode(output[:OUTPUT_WORDS*8],n)
        gradient=list(words[GRAD_START:ELIG_START])
        eligibility=list(words[ELIG_START:LOSS_AT])
        continuation=Continuation(CREDIT_PROFILE,self.artifact_sha256,sha(encode(parameters)),
                                  sha(encode(state)+encode(eligibility)),tuple(state),tuple(eligibility))
        return {'trace':trace,'state':state,'gradient':gradient,'eligibility':eligibility,
                'loss':words[LOSS_AT],'continuation':continuation}

    def close(self):self.native.close()
