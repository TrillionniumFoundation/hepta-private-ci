"""Native training from symbol-terminated records to canonical sparse increments."""
import ctypes as ct
import time

from native_entry import WordMachine
from suffix_inputs import check

SPACE = 8421376
CAP = 524288
ROOM = 11+9*CAP


class NativeSuffix(WordMachine):
    image = "7c7d90cb96406e2105c59970abc912103a6c9dfa375f73f8a01a0226cd1fbd61"

    def __init__(self,path):
        super().__init__(path)
        self.work = ct.create_string_buffer(b"\xcc"*(SPACE+32))
        self.dest = ct.create_string_buffer(ROOM+33)

    def train(self,stream,room=ROOM,space=SPACE):
        if (type(stream) is not bytes or len(stream)>CAP+1 or type(room) is not int or
                type(space) is not int or room<0 or space<0 or room>ROOM or space>SPACE):
            raise ValueError("invalid capacity")
        data = ct.create_string_buffer(stream+b"\xd2"*32)
        ct.memset(self.dest,0x7b,ROOM+32)
        ct.memset(ct.addressof(self.work)+space,0xcc,SPACE+32-space)
        begin = time.perf_counter_ns()
        code = self.run(data,len(stream),self.dest,room,self.work,space)
        elapsed = time.perf_counter_ns()-begin
        check(code in (0,1,2,3),"code")
        raw = self.dest.raw
        end = 0 if code else 8+int.from_bytes(raw[:8],"little")
        guard = ct.string_at(ct.addressof(self.work)+space,SPACE+32-space)
        check(end<=room and raw[end:]==b"\x7b"*(ROOM+32-end)+b"\0" and
              guard==b"\xcc"*(SPACE+32-space) and
              data.raw==stream+b"\xd2"*32+b"\0","write extent")
        return code,raw[8:end],elapsed
