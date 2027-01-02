"""Exact EIC1/EIS1 integer ABI and owned HIA execution, without a fallback."""
from pathlib import Path
import struct
from ..numeric_belief_native_20261231.native_f32_patch_adapter import NativeProgram,identity

D=1<<16


def pack_config(probabilities,hazards,limbs):
    if (type(probabilities) not in (list,tuple) or type(hazards) not in (list,tuple)
            or len(probabilities)!=len(hazards) or not 1<=len(probabilities)<=64
            or type(limbs) is not int or not 2<=limbs<=1023
            or any(type(x) is not int or not 0<=x<=0xffffffff for x in (*probabilities,*hazards))):
        raise ValueError("explicit bounded u32 configuration required")
    return b"EIC1"+struct.pack("<II",len(probabilities),limbs)+b"".join(struct.pack("<II",p,h) for p,h in zip(probabilities,hazards))


def pack_state(masses,limbs,cursor=0,fill=0xa5):
    if (type(masses) not in (list,tuple) or not 2<=len(masses)<=128 or len(masses)%2
            or type(limbs) is not int or not 2<=limbs<=1023
            or type(cursor) is not int or not 0<=cursor<=0xffffffff
            or type(fill) is not int or not 0<=fill<=255
            or any(type(x) is not int or x<0 or x.bit_length()>32*limbs for x in masses)):
        raise ValueError("explicit integer masses and bounded layout required")
    payload=b"".join(x.to_bytes(4*limbs,"little") for x in masses)
    return b"EIS1"+struct.pack("<III",len(masses)//2,limbs,cursor)+payload+bytes([fill])*len(payload)


def unpack_state(envelope):
    if len(envelope)<16 or envelope[:4]!=b"EIS1":raise ValueError("exact state header required")
    k,l,cursor=struct.unpack_from("<III",envelope,4)
    if not 1<=k<=64 or not 2<=l<=1023 or len(envelope)!=16+16*k*l:raise ValueError("exact state extent required")
    masses=[int.from_bytes(envelope[16+4*l*j:16+4*l*(j+1)],"little") for j in range(2*k)]
    return dict(k=k,limbs=l,cursor=cursor,masses=masses)


def reference(config,state,observed):
    if len(config)<12 or len(state)<16 or type(observed) is not int or observed not in (0,1):return 10,state
    k,l=struct.unpack_from("<II",config,4)
    sk,sl,cursor=struct.unpack_from("<III",state,4)
    if (config[:4]!=b"EIC1" or state[:4]!=b"EIS1" or (k,l)!=(sk,sl)
            or not 1<=k<=64 or not 2<=l<=1023 or len(config)!=12+8*k or len(state)!=16+16*k*l):return 10,state
    if cursor==0xffffffff:return 14,state
    pairs=[struct.unpack_from("<II",config,12+8*j) for j in range(k)]
    if any(not 0<p<D or h>D//2 for p,h in pairs):return 11,state
    masses=unpack_state(state)["masses"]
    for value in masses:
        if value.bit_length()>32*(l-1):return 13,state
        if value==0:return 12,state
    output=[]
    for j,(p,h) in enumerate(pairs):
        a,b=masses[2*j:2*j+2]
        if cursor:a,b=(D-h)*a+h*b,h*a+(D-h)*b
        ep=p if observed else D-p
        output.extend((ep*a,(D-ep)*b))
    raw=b"".join(value.to_bytes(4*l,"little") for value in output)
    return 0,state[:12]+struct.pack("<I",cursor+1)+raw+raw


class NativeExactBank(NativeProgram):
    def __init__(self,hepta_root,workdir):
        c=pack_config([3*D//4],[0],4);s=pack_state([1,1],4)
        _,after=reference(c,s,1)
        bad=pack_config([0],[0],4)
        examples=((c,s,1,0),(c,after,0,0),(bad,s,1,11))
        cases=[dict(function="exact_bank_step",arguments=[{"bytes_hex":cc.hex()},{"bytes_hex":ss.hex()},o],
            expected=dict(status="returned",values=[code])) for cc,ss,o,code in examples]
        self.calls=[]
        super().__init__(hepta_root,workdir,"exact_bank_step",Path(__file__).with_name("exact_bank_step.hepta").read_bytes(),cases,1048576)

    def step(self,config,state,observed,request_key=None):
        if type(observed) is not int or not 0<=observed<=0xffffffff:raise ValueError("u32 observation required")
        code,after,receipt=self.run(config,state,(observed,),request_key)
        self.calls.append(dict(config=identity(config),before=identity(state),after=identity(after),observation=observed,
            status=code,request_key=request_key or self.function+"/"+str(self.sequence),native_receipt=receipt))
        return code,after,receipt
