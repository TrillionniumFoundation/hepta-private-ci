"""Sealed native loading, exact byte transport and safe overlap test allocations."""
import ctypes,fcntl,hashlib,os,struct,time
from full_update_contract import *
from full_native_runner import full_request,decode_full,encode

class NativeUpdate:
    def __init__(self,path,digest):
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:raise ValueError('native image identity')
        self.fd=os.memfd_create('hcsn-full-update',os.MFD_ALLOW_SEALING)
        try:
            data=memoryview(raw)
            while data:
                n=os.write(self.fd,data)
                if n<=0:raise OSError('short native image write')
                data=data[n:]
            fcntl.fcntl(self.fd,getattr(fcntl,'F_ADD_SEALS',1033),15)
            if fcntl.fcntl(self.fd,getattr(fcntl,'F_GET_SEALS',1034))!=15:raise ValueError('unsealed native image')
            self.lib=ctypes.CDLL(f'/proc/self/fd/{self.fd}');self.fn=self.lib.event_full_update
            self.fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
            self.fn.restype=ctypes.c_uint64
        except BaseException:os.close(self.fd);self.fd=None;raise
        self.calls=0

    def request(self,parameters,case,rate):
        raw=bytearray(full_request(parameters,case['rows'],case['state'],case['targets']))
        struct.pack_into('<q',raw,0,FULL_UPDATE_VERSION)
        return bytes(raw)+struct.pack('<q',rate)

    def call(self,raw,extent=FULL_UPDATE_OUTPUT_WORDS*8):
        inp=(ctypes.c_ubyte*len(raw)).from_buffer_copy(raw)
        out=(ctypes.c_ubyte*extent).from_buffer_copy(b'\xa5'*extent);self.calls+=1
        wall=time.perf_counter_ns();cpu=time.process_time_ns();status=self.fn(inp,len(raw),out,extent)
        cost={'native_wall_ns':time.perf_counter_ns()-wall,'native_cpu_ns':time.process_time_ns()-cpu}
        return status,bytes(out),bytes(inp),cost

    def overlap(self,raw,offset):
        extent=FULL_UPDATE_OUTPUT_WORDS*8;shared=bytearray(b'\xa5'*(extent+16));shared[:len(raw)]=raw
        before=bytes(shared);buffer=(ctypes.c_ubyte*len(shared)).from_buffer(shared)
        address=ctypes.addressof(buffer);self.calls+=1;wall=time.perf_counter_ns();cpu=time.process_time_ns()
        status=self.fn(address,len(raw),address+offset,extent)
        cost={'native_wall_ns':time.perf_counter_ns()-wall,'native_cpu_ns':time.process_time_ns()-cpu}
        return status,before,bytes(shared),cost

    def decode(self,raw,n):
        words=list(struct.unpack('<'+'q'*FULL_UPDATE_OUTPUT_WORDS,raw))
        return {'before':decode_full(raw[:FULL_OUTPUT_WORDS*8],n),'parameters':words[NEW_PARAMETERS:NEW_STATE],
          'fresh_restart_state':words[NEW_STATE:NEW_LOSS],'loss':words[NEW_LOSS],
          'changed':words[CHANGED_COORDINATES],'words':words}

    def close(self):
        if self.fd is not None:os.close(self.fd);self.fd=None
