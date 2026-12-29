"""Byte transport with distinct old-parameter and fresh-parameter checkpoints."""
import ctypes,hashlib,struct
from update_contract import *
from qualify import Native,decode,encode
from credit_native_runner import Continuation

def sha(data):return hashlib.sha256(data).hexdigest()

class NativeUpdate:
    def __init__(self,artifact,expected_sha256):
        self.native=Native(artifact,expected_sha256);self.artifact_sha256=expected_sha256;self.calls=0
        self.native.fn=self.native.lib.event_update
        self.native.fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        self.native.fn.restype=ctypes.c_uint64

    def request(self,parameters,rows,targets,rate):
        if len(parameters)!=PARAMETERS or len(rows)!=len(targets) or any(len(t)!=HEADS for t in targets):
            raise ValueError('complete parameters and all seven targets required')
        words=[UPDATE_VERSION,len(rows),D,L,INPUT,HEADS,PARAMETERS,40]+list(parameters)+[Q//2]*STATE_WORDS
        for reset,features in rows:words.extend([reset]+list(features))
        words.extend([0]*ELIGIBILITY)
        for target in targets:words.extend(target)
        words.append(rate);return encode(words)

    def call_raw(self,request,output_bytes=UPDATE_OUTPUT_WORDS*8):
        self.calls+=1;return self.native.call(request,output_bytes)

    def checkpoint(self,parameters,state,eligibility):
        return Continuation(CREDIT_PROFILE,self.artifact_sha256,sha(encode(parameters)),
                            sha(encode(state)+encode(eligibility)),tuple(state),tuple(eligibility))

    def decode(self,output,n,old_parameters):
        words=struct.unpack('<'+'q'*UPDATE_OUTPUT_WORDS,output)
        trace,state=decode(output[:OUTPUT_WORDS*8],n)
        old_eligibility=list(words[ELIG_START:LOSS_AT])
        before={'trace':trace,'state':state,'gradient':list(words[GRAD_START:ELIG_START]),
                'eligibility':old_eligibility,'loss':words[LOSS_AT],
                'continuation':self.checkpoint(old_parameters,state,old_eligibility)}
        parameters=list(words[NEW_PARAMETERS:NEW_STATE])
        fresh_state=list(words[NEW_STATE:NEW_ELIGIBILITY])
        fresh_eligibility=list(words[NEW_ELIGIBILITY:NEW_LOSS])
        return {'before':before,'parameters':parameters,'state':fresh_state,'eligibility':fresh_eligibility,
                'loss':words[NEW_LOSS],'changed':words[CHANGED_COORDINATES],
                'restart':self.checkpoint(parameters,fresh_state,fresh_eligibility)}

    def close(self):self.native.close()
