"""One-process retained-image calls; no model or nonlinear math."""
import os, ctypes, mmap, fcntl, hashlib
from pathlib import Path
from fixed_cases import EXPORTS, SHAPES, wire_case

class Native:
    def __init__(self,evidence):
        self.e=evidence
        self.fds=[]
        self.libraries=[]
        self.functions={}
        self.counts={"image_load_attempts":0,"image_loads":0,"native_intents":0,"native_returns":0,
                     "shim_get":0,"shim_set":0,"shim_mask":0,"mprotect":0,
                     "by_kernel":{name:0 for name in EXPORTS}}
        self.libc=ctypes.CDLL(None,use_errno=True)
        self.protect=self.libc.mprotect
        self.protect.argtypes=(ctypes.c_void_p,ctypes.c_size_t,ctypes.c_int)
        self.protect.restype=ctypes.c_int
        self.shim=None
        self.original=None
        self.images={}
    def load(self,path):
        raw,pin=self.e.read(path,self.images[Path(path).name],maximum=1024*1024)
        fd=os.memfd_create("ndu-fp64-qualified-image",
                          os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
        self.fds.append(fd)
        self.e.write_fd(fd,raw)
        seals=fcntl.F_SEAL_WRITE|fcntl.F_SEAL_GROW|fcntl.F_SEAL_SHRINK|fcntl.F_SEAL_SEAL
        fcntl.fcntl(fd,fcntl.F_ADD_SEALS,seals)
        if fcntl.fcntl(fd,fcntl.F_GET_SEALS)!=seals:
            raise ValueError("ELF seal mismatch")
        if hashlib.sha256(os.pread(fd,len(raw)+1,0)).hexdigest()!=pin["sha256"]:
            raise ValueError("sealed ELF bytes mismatch")
        self.counts["image_load_attempts"]+=1
        self.e.event("retained_image_load_intent",{"file":pin,"sealed_fd":fd,"seals":seals})
        lib=ctypes.CDLL("/proc/self/fd/"+str(fd))
        self.counts["image_loads"]+=1
        self.libraries.append(lib)
        self.e.event("retained_image_loaded",{"file":pin,"sealed_fd":fd,"seals":seals})
        return lib
    def prepare(self,root,images):
        self.images=dict(images)
        if set(self.images)!={"MXCSR.so","raw.so","checked.so"}:
            raise ValueError("exact three built-image identities required")
        self.shim=self.load(Path(root)/"MXCSR.so")
        self.shim.q_mxcsr_get.argtypes=()
        self.shim.q_mxcsr_get.restype=ctypes.c_uint32
        self.shim.q_mxcsr_set.argtypes=(ctypes.c_uint32,)
        self.shim.q_mxcsr_set.restype=None
        self.shim.q_mxcsr_mask.argtypes=()
        self.shim.q_mxcsr_mask.restype=ctypes.c_uint32
        self.e.event("mxcsr_capability_intent",{"image":self.images["MXCSR.so"]})
        self.original=self.get()
        self.counts["shim_mask"]+=1
        mask=int(self.shim.q_mxcsr_mask())
        if mask&0x0000ffff!=0x0000ffff:
            raise ValueError("full predeclared MXCSR/DAZ modes unsupported")
        self.e.event("mxcsr_capability",{"original":self.original,"mask":mask})
        for kind,name in EXPORTS.items():
            lib=self.load(Path(root)/(kind+".so"))
            fn=getattr(lib,name)
            fn.argtypes=((ctypes.c_uint64,ctypes.c_uint64) if kind=="raw" else
                         (ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64))
            fn.restype=ctypes.c_uint64
            self.functions[kind]=fn
    def get(self):
        self.counts["shim_get"]+=1
        return int(self.shim.q_mxcsr_get())
    def set(self,value):
        self.counts["shim_set"]+=1
        self.shim.q_mxcsr_set(value)
    def permission(self,address,prot):
        self.counts["mprotect"]+=1
        if self.protect(address,mmap.PAGESIZE,prot)!=0:
            raise OSError(ctypes.get_errno(),"mprotect")
    def run(self,row):
        if row["kernel"]=="raw":return self.run_raw(row)
        self.e.check()
        if self.counts["native_intents"]>=118:
            raise ValueError("native invocation cap")
        self.e.event("case_started",wire_case(row))
        kind=row["kernel"]
        size,outsize=SHAPES[kind]
        extent=max(size,outsize)
        wire=b"".join(x.to_bytes(8,"little") for x in row["words"])
        if len(wire)!=size:raise ValueError("frozen input words shape")
        il,ol=row["input_length"],row["output_length"]
        pointer=row["pointer_case"]
        expected_return=int(row["expected_return_decimal"])
        expected=(None if row["expected_word_hex"] is None else
                  (int(row["expected_word_hex"],16),))
        source=mmap.mmap(-1,mmap.PAGESIZE,prot=mmap.PROT_READ|mmap.PROT_WRITE)
        output=source if pointer=="adjacent" else mmap.mmap(
            -1,mmap.PAGESIZE,prot=mmap.PROT_READ|mmap.PROT_WRITE)
        source[:]=b"\xa5"*mmap.PAGESIZE
        if output is not source:output[:]=b"\xd3"*mmap.PAGESIZE
        source[16:16+size]=wire
        sa=ctypes.addressof(ctypes.c_char.from_buffer(source))
        oa=ctypes.addressof(ctypes.c_char.from_buffer(output))
        offset=16+size if pointer=="adjacent" else 16
        sp=sa+16
        op=oa+offset
        if pointer=="null":sp=0
        elif pointer=="wrap":sp=(1<<64)-4
        elif pointer=="overlap":op=sp
        elif pointer=="partial_overlap":op=sp+1
        before_source=source[:];before_output=output[:]
        record={"case":wire_case(row),"expected_return_decimal":str(expected_return),
                "expected_words_hex":None if expected is None else [f"{x:016x}" for x in expected],
                "source_before_hex":before_source.hex(),
                "output_before_hex":before_output.hex(),
                "source_offset":16,"output_offset":offset,
                "source_argument_decimal":str(sp),"output_argument_decimal":str(op),
                "native_returned":False}
        self.counts["native_intents"]+=1
        self.counts["by_kernel"][kind]+=1
        self.e.event("native_intent",record)
        readonly=False;saved=None;primary=None;returned=False;result=None
        try:
            if output is not source:
                self.permission(sa,mmap.PROT_READ);readonly=True
            saved=self.get()
            self.set(row["mxcsr"])
            pre=self.get()
            if pre!=row["mxcsr"]:
                raise ValueError("MXCSR setup did not read back")
            # No journal, floating arithmetic, timer or callback between these reads.
            result=int(self.functions[kind](sp,il,op,ol))
            returned=True
            self.counts["native_returns"]+=1
            post=self.get()
            record.update(native_returned=True,return_decimal=str(result),
                          abi_status=result>>32,core_status=result&0xffffffff,
                          mxcsr_before=pre,mxcsr_after=post)
            if result!=expected_return or pre!=post:
                raise AssertionError("native return or full MXCSR mismatch")
            desired=bytearray(before_output)
            if result==0:
                data=b"".join(x.to_bytes(8,"little") for x in expected)
                desired[offset:offset+outsize]=data
            expected_source=bytes(desired) if output is source else before_source
            after_source,after_output=source[:],output[:]
            record.update(source_after_hex=after_source.hex(),
                          output_after_hex=after_output.hex())
            if after_source!=expected_source or after_output!=bytes(desired):
                raise AssertionError("full caller page/canary mismatch")
            if source[16:16+size]!=wire:
                raise AssertionError("source bytes changed")
            record["input_unchanged"]=True
            record["all_output_bytes_checked"]=True
            record["passed"]=True
            if row.get("post_checkpoint_reject"):
                self.e.event("raw_return_before_contract_refusal",record)
                try:
                    raise RuntimeError("predeclared fixture post-return checkpoint refusal")
                except RuntimeError as error:
                    record["first_owner_error"]={"type":type(error).__name__,"message":str(error)}
                record.update(post_checkpoint="EXPECTED_CONTRACT_REJECTION",
                              publish=False,raw_return_retained_before_rejection=True,
                              scope="synthetic owner contract, not NDU EpisodeCounter qualification")
        except BaseException as error:
            primary=error
            if returned:
                record.update(native_returned=True,return_decimal=str(result),
                              abi_status=result>>32,core_status=result&0xffffffff)
            record["error"]={"type":type(error).__name__,"message":str(error)}
            record["passed"]=False
            self.e.fail("native:"+row["id"],error)
            self.e.finalization()
        finally:
            if saved is not None:
                try:
                    self.set(saved)
                    restored=self.get()
                    record["caller_mxcsr_restored"]=restored
                    if restored!=saved:raise AssertionError("caller restore mismatch")
                except BaseException as error:
                    self.e.fail("mxcsr-restore:"+row["id"],error)
                    if primary is None:primary=error
            if readonly:
                self.e.cleanup("source-permission:"+row["id"],
                               lambda:self.permission(sa,mmap.PROT_READ|mmap.PROT_WRITE))
            try:
                record.setdefault("source_after_hex",source[:].hex())
                record.setdefault("output_after_hex",output[:].hex())
                self.e.event("native_outcome",record)
            except BaseException as error:
                self.e.fail("native-evidence:"+row["id"],error)
                if primary is None:primary=error
            self.e.cleanup("source-map-close:"+row["id"],source.close)
            if output is not source:self.e.cleanup("output-map-close:"+row["id"],output.close)
        if primary is not None:raise primary
        if self.e.first_error is not None:raise ValueError("cleanup failed after native row")
        return {"id":row["id"],"kernel":kind,"reference_id":row["reference_id"],"passed":True,
                "return_decimal":str(result),"input_unchanged":True,
                "mxcsr_preserved":True,
                "output_words_hex_order":"little-endian bytes per word",
                "output_words_hex":None if result else [
                    after_output[i:i+8].hex() for i in range(offset,offset+outsize,8)]}
    def run_raw(self,row):
        self.e.check()
        if self.counts["native_intents"]>=118:raise ValueError("native invocation cap")
        words=row["words"]
        if len(words)!=2 or any(type(x) is not int or not 0<=x<(1<<64) for x in words):
            raise ValueError("two full u64 scalar arguments")
        expected=int(row["expected_word_hex"],16)
        record={"case":wire_case(row),"expected_word_hex":f"{expected:016x}",
                "native_returned":False,"scope":"raw scalar return, not packed ABI status"}
        self.e.event("case_started",wire_case(row))
        self.counts["native_intents"]+=1
        self.counts["by_kernel"]["raw"]+=1
        self.e.event("native_intent",record)
        saved=None;primary=None;returned=False;result=None
        try:
            saved=self.get()
            self.set(row["mxcsr"])
            pre=self.get()
            if pre!=row["mxcsr"]:raise ValueError("MXCSR setup did not read back")
            result=int(self.functions["raw"](words[0],words[1]))
            returned=True
            self.counts["native_returns"]+=1
            post=self.get()
            record.update(native_returned=True,return_decimal=str(result),
                          result_hex=f"{result:016x}",mxcsr_before=pre,mxcsr_after=post)
            if result!=expected or pre!=post:
                raise AssertionError("raw division word or full MXCSR mismatch")
            record["passed"]=True
        except BaseException as error:
            primary=error
            if returned:
                record.update(native_returned=True,return_decimal=str(result),result_hex=f"{result:016x}")
            record.update(passed=False,error={"type":type(error).__name__,"message":str(error)})
            self.e.fail("native:"+row["id"],error);self.e.finalization()
        finally:
            if saved is not None:
                try:
                    self.set(saved)
                    restored=self.get()
                    record["caller_mxcsr_restored"]=restored
                    if restored!=saved:raise AssertionError("caller restore mismatch")
                except BaseException as error:
                    self.e.fail("mxcsr-restore:"+row["id"],error)
                    if primary is None:primary=error
            try:self.e.event("native_outcome",record)
            except BaseException as error:
                self.e.fail("native-evidence:"+row["id"],error)
                if primary is None:primary=error
        if primary is not None:raise primary
        if self.e.first_error is not None:raise ValueError("cleanup failed after raw native row")
        return {"id":row["id"],"kernel":"raw","reference_id":row["reference_id"],
                "passed":True,"return_decimal":str(result),"result_hex":f"{result:016x}",
                "mxcsr_preserved":True,"input_words_hex":[f"{x:016x}" for x in words]}
    def close(self):
        if self.original is not None:
            self.e.cleanup("whole-mxcsr-restore",lambda:self.set(self.original))
            def verify():
                if self.get()!=self.original:raise ValueError("whole MXCSR restore")
            self.e.cleanup("whole-mxcsr-check",verify)
        for fd in self.fds:self.e.cleanup("image-fd-close",lambda fd=fd:os.close(fd))
