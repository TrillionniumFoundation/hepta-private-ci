"""Fresh descriptor slots for one deployment. No text conversion in the hot path."""
from ctypes import c_ubyte,create_string_buffer
import os
from .bench import HEADER,OUTPUT
from ..protocol import tag,M,check


class Bank:
    def __init__(self,name,execute):
        self.key=tag(name)
        self.execute=execute
        self.generation=0
        self.removed=M
        self.phase=0
        self.mask=0
        self.sealed=False
        self.handle=object()
        self.buffer=bytearray(248)
        self.input=(c_ubyte*248).from_buffer(self.buffer)
        self.output=create_string_buffer(48)
        self.current=None
        self.header()

    def header(self):
        HEADER.pack_into(self.buffer,0,self.key,self.removed,self.phase,0)

    def read(self,j,fd):
        check(type(j) is int and 0<=j<M and self.removed==M and not self.sealed)
        check(not (self.mask&(1<<j)))
        index=8*(j+1)+120*self.phase
        slot=memoryview(self.buffer)[index:index+8]
        # One fixed message per bound blocking descriptor at this barrier.
        pos=0
        try:
            while pos<8:
                n=os.readv(fd,[slot[pos:]])
                if not n:
                    raise EOFError("incomplete producer message")
                pos+=n
        except BaseException:
            slot[:]=bytes(8)
            self.current=None
            self.sealed=True
            raise
        self.mask|=1<<j

    def close_phase(self):
        check(not self.sealed and self.mask==(1<<M)-1)
        self.sealed=True
        self.current=None
        return self._receive()

    def _receive(self):
        check(self.execute(self.input,248,self.output,48)==0,"invalid message")
        header,a,b,early,code,q=OUTPUT.unpack(self.output.raw)
        check(header==int.from_bytes(self.buffer[:8],"little"))
        self.current=(self.handle,self.generation,self.phase,early,code,q)
        return self.current

    def _valid(self,receipt):
        check(self.sealed and self.current is not None and receipt==self.current)

    def resume(self,receipt):
        self._valid(receipt)
        check(self.removed==M and not self.phase and self.current[3])
        self.current=None
        self.phase=1
        self.mask=0
        self.sealed=False
        self.header()

    def use(self,receipt):
        self._valid(receipt)
        return (0,4,-4)[self.current[4]]

    def remove(self,j):
        self._valid(self.current)
        check(self.phase or not self.current[3],"continuation outstanding")
        check(type(j) is int and 0<=j<M and self.removed==M)
        self.generation+=1
        self.current=None
        self.removed=j
        self.mask&=~(1<<j)
        self.header()
        for offset in (8,128):
            pos=offset+j*8
            self.buffer[pos:pos+8]=bytes(8)
        return self._receive()
