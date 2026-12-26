"""At most 28 unique full319 head calls for the new old33 rank search.
Source only until admission. No H, argmax export, compiler, DP or retry.
"""
import ctypes
import hashlib
import os
import struct
import sys
import time
from exact_words import need,finite,u64,MAG64

HEADER_BYTES=256
ROW_BYTES=424
Q_BYTES=1176
MAX_ROWS=319
MAX_QUERIES=28
LOWER,UPPER=1134692051,1134696389
EXPORT="hia_saved_head_f64_seq48_v1"
KERNEL_SHA="a9198b3b9a10478897af5bdf5d51de48dab1a6f176da563efef495fd65d0e49d"

class Guarded:
    def __init__(self,raw):
        need(type(raw) is bytes,"immutable initial buffer bytes")
        self.n=len(raw)
        self.left=bytes([0xa5])*32
        self.right=bytes([0x5a])*32
        self.before=self.left+raw+self.right
        self.array=(ctypes.c_ubyte*len(self.before)).from_buffer_copy(self.before)
        self.pointer=ctypes.addressof(self.array)+32
    def whole(self):return bytes(self.array)
    def data(self):return self.whole()[32:32+self.n]
    def canaries(self):
        raw=self.whole()
        return raw[:32]==self.left and raw[-32:]==self.right

class FloatEnvironment:
    def __init__(self,libm_path,counters):
        self.c=counters
        self.c["libm_load_intents"]+=1
        self.handle=ctypes.CDLL(str(libm_path),mode=os.RTLD_NOW|os.RTLD_LOCAL)
        self.c["libm_loads_returned"]+=1
        self.get_fn=self.handle.fegetenv
        self.set_fn=self.handle.fesetenv
        for function in (self.get_fn,self.set_fn):
            function.argtypes=[ctypes.c_void_p]
            function.restype=ctypes.c_int
    def get(self):
        need(self.c["fegetenv_call_intents"]<3*MAX_QUERIES,"at most 84 direct fenv reads")
        buffer=(ctypes.c_ubyte*32)()
        self.c["fegetenv_call_intents"]+=1
        result=self.get_fn(ctypes.addressof(buffer))
        self.c["fegetenv_calls_returned"]+=1
        need(result==0,"glibc x86_64 fegetenv success")
        raw=bytes(buffer)
        return raw,struct.unpack_from("<I",raw,28)[0]
    def restore(self,raw):
        need(type(raw) is bytes and len(raw)==32 and self.c["fesetenv_call_intents"]<MAX_QUERIES,
             "at most 28 direct restores of the original full fenv")
        buffer=(ctypes.c_ubyte*32).from_buffer_copy(raw)
        self.c["fesetenv_call_intents"]+=1
        result=self.set_fn(ctypes.addressof(buffer))
        self.c["fesetenv_calls_returned"]+=1
        need(result==0,"glibc x86_64 fesetenv success")

def _digest(value):
    need(type(value) is str and len(value)==64 and value==value.lower(),"full lowercase pinned SHA")
    out=bytes.fromhex(value)
    need(len(out)==32,"complete commitment")
    return out

def trusted_header(n,commitments,generation):
    need(type(n) is int and n==MAX_ROWS,"complete frozen 319-state axis")
    need(type(generation) is int and 0<=generation<(1<<64),"fixed artifact generation")
    need(set(commitments)=={"owner","checkpoint","body_preprocess_profile","rows","problem"},
         "five separately authenticated commitments")
    out=bytearray(HEADER_BYTES)
    out[:8]=b"HQ64HD01"
    struct.pack_into("<7Q",out,8,1,n,ROW_BYTES,147,8,0,n)
    for offset,name in ((64,"owner"),(96,"checkpoint"),(128,"body_preprocess_profile"),
                        (160,"rows"),(192,"problem")):
        out[offset:offset+32]=_digest(commitments[name])
    struct.pack_into("<4Q",out,224,generation,1,0,0)
    return bytes(out)

def validate_wire_inputs(q_words,rows,n,counters):
    need(type(q_words) is bytes and len(q_words)==Q_BYTES,"complete literal Q147")
    bound=(1023+500)<<52
    for i in range(147):
        word=u64(q_words[8*i:8*i+8])
        need(finite(word) and (word&MAG64)<=bound,"native finite coefficient magnitude bound")
        counters["native_parameter_domain_word_checks"]+=1
    need(type(rows) is bytes and len(rows)==ROW_BYTES*n,"complete fixed compact rows")
    for i in range(n):
        row=rows[i*ROW_BYTES:(i+1)*ROW_BYTES]
        for k in range(48):
            word=u64(row[8*k:8*k+8])
            need(finite(word) and (word&MAG64)<=0x3ff0000000000000,"literal H48 native domain")
            counters["native_H_domain_word_checks"]+=1
        need(row[384:392]==(0x3ff0000000000000).to_bytes(8,"little"),"exact positive-one bias")
        need(row[392:400]==bytes(8),"fixed STOP positive zero")
        need(finite(u64(row[400:408])) and finite(u64(row[408:416])),"finite fixed terminal words")
        need(1<=u64(row[416:424])<=63,"complete nonempty six-action mask")
        counters["native_row_domain_checks"]+=1

def parse_returned_output(raw,rows,n,counters):
    need(len(raw)==48+56*n and raw[:8]==b"HFARGM01"
         and struct.unpack_from("<5Q",raw,8)==(1,n,6,56,0),"complete actual HFARGM01 output")
    result=[]
    for i in range(n):
        block=raw[48+56*i:48+56*(i+1)]
        mask=u64(block[:8])
        scores=[u64(block[8+8*j:16+8*j]) for j in range(6)]
        row=rows[ROW_BYTES*i:ROW_BYTES*(i+1)]
        need(mask==u64(row[416:424]) and all(finite(w) for w in scores),"actual finite scores and unchanged mask")
        need(block[8:16]==row[392:400] and block[40:48]==row[400:408]
             and block[48:56]==row[408:416],"original fixed STOP/Call/Put bytes copied")
        counters["native_fixed_score_word_comparisons"]+=3
        result.append({"mask":mask,"score_words":scores})
    return result

class NativeProbe:
    def __init__(self,elf_path,libm_path,out,counters):
        self.c=counters;self.out=out;self.labels=set()
        need(sys.platform=="linux" and sys.byteorder=="little"
             and os.uname().machine in ("x86_64","amd64") and struct.calcsize("P")==8
             and ctypes.sizeof(ctypes.c_uint64)==8,"retained Linux LP64 little-endian x86_64 ABI")
        # The caller has already read, pinned and authorized both exact file paths.
        need(hashlib.sha256(elf_path.read_bytes()).hexdigest()==KERNEL_SHA,"retained exact qualified ELF")
        self.environment=FloatEnvironment(libm_path,counters)
        need(self.c["target_ELF_load_intents"]==0,"one retained ELF load")
        out.event({"kind":"BEFORE_RETAINED_ELF_LOAD","sha256":KERNEL_SHA})
        self.c["target_ELF_load_intents"]+=1
        self.handle=ctypes.CDLL(str(elf_path),mode=os.RTLD_NOW|os.RTLD_LOCAL)
        self.c["target_ELF_loads_returned"]+=1
        self.function=getattr(self.handle,EXPORT)
        self.function.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3
        self.function.restype=ctypes.c_uint32
        out.event({"kind":"AFTER_RETAINED_ELF_LOAD","sha256":KERNEL_SHA})

    def run(self,rank,ordinal,q_words,rows,n,commitments,generation,budget):
        need(type(rank) is int and LOWER<=rank<=UPPER and rank not in self.labels
             and len(self.labels)<MAX_QUERIES and type(ordinal) is int
             and ordinal==len(self.labels),"unique ordered bounded native rank request")
        self.labels.add(rank)
        label=f"{ordinal:02d}_rank_{rank:010d}"
        budget()
        validate_wire_inputs(q_words,rows,n,self.c)
        expected=trusted_header(n,commitments,generation)
        # Trusted bytes are constructed from separately pinned inputs before request construction;
        # they are not copied from an unverified incoming wire.
        wire=expected+q_words+rows
        need(len(wire)==HEADER_BYTES+Q_BYTES+n*ROW_BYTES,"fixed request length")
        inp=Guarded(wire);trusted=Guarded(expected)
        initial=bytes([0xd3])*(48+56*n);output=Guarded(initial)
        prefix="native_calls/"+label
        wire_pin=self.out.save(prefix+"/REQUEST.bin",wire)
        expected_pin=self.out.save(prefix+"/TRUSTED_HEADER.bin",expected)
        self.out.save(prefix+"/INPUT_GUARDED_BEFORE.bin",inp.before)
        self.out.save(prefix+"/EXPECTED_GUARDED_BEFORE.bin",trusted.before)
        self.out.save(prefix+"/OUTPUT_GUARDED_BEFORE.bin",output.before)
        self.out.event({"kind":"NATIVE_CALL_INTENT","label":label,"rows":n,
                        "wire":wire_pin,"trusted_header":expected_pin,
                        "fixed_checkpoint_sha256":commitments["checkpoint"]})
        # Time conversion/logging takes place before the pre-call MXCSR snapshot.
        started=time.monotonic()
        before=None;after=None;restored=None;status=None;errors=[]
        try:
            before=self.environment.get()
            need((before[1]&(0x6000|0x8000|0x0040))==0
                 and (before[1]&0x1f80)==0x1f80,
                 "RN, gradual underflow, all SSE exception masks before target")
            need(self.c["native_head_call_intents"]<MAX_QUERIES,"28 target entries maximum")
            self.c["native_head_call_intents"]+=1
            status=int(self.function(inp.pointer,inp.n,trusted.pointer,trusted.n,output.pointer,output.n))
            self.c["native_head_calls_returned"]+=1
            if status==0:
                # Count completed source-defined operations even if a later postcondition fails.
                self.c["native_status0_calls_returned"]+=1
                self.c["native_status0_rows_returned"]+=n
                self.c["source_defined_Q_dots_for_status0_returns"]+=3*n
                self.c["source_defined_RN_muls_for_status0_returns"]+=144*n
                self.c["source_defined_RN_adds_for_status0_returns"]+=147*n
            after=self.environment.get()
        except BaseException as error:
            errors.append({"phase":"target_or_after_read","type":type(error).__name__,"message":str(error)})
        finally:
            if before is not None:
                try:
                    self.environment.restore(before[0])
                    restored=self.environment.get()
                except BaseException as error:
                    errors.append({"phase":"fenv_restore","type":type(error).__name__,"message":str(error)})
        elapsed=time.monotonic()-started
        raw=output.data()
        output_pin=self.out.save(prefix+"/OUTPUT.bin",raw)
        self.out.save(prefix+"/INPUT_GUARDED_AFTER.bin",inp.whole())
        self.out.save(prefix+"/EXPECTED_GUARDED_AFTER.bin",trusted.whole())
        self.out.save(prefix+"/OUTPUT_GUARDED_AFTER.bin",output.whole())
        readonly=inp.whole()==inp.before and trusted.whole()==trusted.before
        canaries=inp.canaries() and trusted.canaries() and output.canaries()
        environment_ok=(before is not None and after is not None and restored is not None
                        and before[1]==after[1]==restored[1])
        refusal_unchanged=(status==0 or output.whole()==output.before)
        report={"label":label,"rank":rank,"ordinal":ordinal,"status":status,"rows":n,"output":output_pin,"errors":errors,
                "readonly_full_bytes_unchanged":readonly,"canaries_unchanged":canaries,
                "nonzero_status_output_unchanged":refusal_unchanged,
                "mxcsr_unchanged_and_restored":environment_ok,
                "fenv_before":None if before is None else {"raw_hex":before[0].hex(),"mxcsr":before[1]},
                "fenv_after":None if after is None else {"raw_hex":after[0].hex(),"mxcsr":after[1]},
                "fenv_restored":None if restored is None else {"raw_hex":restored[0].hex(),"mxcsr":restored[1]},
                "fenv_claim_scope":"MXCSR equality; complete raw fenv retained without whole-fenv equality claim",
                "wall_seconds":elapsed,"source_operation_count_is_hardware_trace":False,
                "unknown_call_repeated":False}
        report["memory_fenv_status_passed"]=bool(status==0 and not errors and readonly and canaries
                                                and environment_ok and refusal_unchanged)
        self.out.json(prefix+"/CALL_RESULT.json",report)
        self.out.event({"kind":"NATIVE_CALL_RETURN_OR_FAILURE","label":label,"report":report})
        need(report["memory_fenv_status_passed"],"retained native status/memory/MXCSR postconditions")
        parsed=parse_returned_output(raw,rows,n,self.c)
        self.c["native_fully_qualified_probe_calls"]+=1
        self.c["native_fully_qualified_probe_rows"]+=n
        return parsed,report
