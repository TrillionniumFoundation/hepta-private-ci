"""Linux x86-64 bridge to the pinned W17 HIA objects used by W19.
Only pre-hashed objects are linked. The linked image and each object stay in memfd.
"""
import ctypes as c
import fcntl
import hashlib
import os
import platform
import struct
import subprocess
import sys

OBJECTS = {
    'w17_exchange.o':'cfbef4e7c7e3e9c49c420f279470e02c6668d43e28eb0dd6dbf3d7496e726708',
    'w17_choose.o':'3d1f09fdcf49dd2be5f4cbb3c875814601efed47ae19973b682fa0beb549d59f'
}
OFFSET, SIZE, WORDS = 472, 9988, 2379
digest = lambda b:hashlib.sha256(b).hexdigest()


class Rejected(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise Rejected(code)


def memfd(name, raw=b''):
    fd=os.memfd_create(name,os.MFD_CLOEXEC|os.MFD_ALLOW_SEALING)
    if raw:
        require(os.write(fd,raw)==len(raw),'SHORT_WRITE')
        fcntl.fcntl(fd,1033,15)  # F_ADD_SEALS: seal, shrink, grow and write
    return fd


class Engine:
    def __init__(self, directory):
        require(sys.platform=='linux' and platform.machine()=='x86_64' and sys.byteorder=='little',
                'UNSUPPORTED_ABI')
        fds=[]
        try:
            for name,expected in OBJECTS.items():
                buf=(directory/name).read_bytes()
                require(digest(buf)==expected,'HIA_OBJECT_PIN')
                fds.append(memfd(name,buf))
            fds.append(memfd('wsp20-native'))
            paths=['/proc/self/fd/'+str(fd) for fd in fds]
            result=subprocess.run(['/usr/bin/ld','-shared','-z','noexecstack','-z','relro','-z','now',
                                   '-o',paths[-1],*paths[:-1]],pass_fds=tuple(fds),env={'LANG':'C'},
                                  capture_output=True, timeout=15)
            require(result.returncode==0 and os.fstat(fds[-1]).st_size>0,'LINK_FAILED')
            fcntl.fcntl(fds[-1],1033,15)
            self.lib=c.CDLL(paths[-1],mode=os.RTLD_LOCAL|os.RTLD_NOW)
        finally:
            for fd in fds:os.close(fd)
        self.exchange=self.lib.w17_exchange
        self.exchange.argtypes=[c.c_void_p,c.c_uint64,c.c_void_p,c.c_uint64,c.c_int64]
        self.exchange.restype=c.c_uint32
        self.choose=self.lib.w17_choose
        self.choose.argtypes=[c.c_void_p,c.c_uint64]
        self.choose.restype=c.c_uint32
        self.forwards=0
        self.inverses=0
        self.chosen=0

    def minimum(self, costs):
        require(1<=len(costs)<=8 and all(type(n) is int and 0<=n<2**50 for n in costs),
                'CHOICE_DOMAIN')
        buf=(c.c_int64*len(costs))(*costs)
        pos=self.choose(buf,c.sizeof(buf))
        require(pos==costs.index(min(costs)),'CHOICE_MISMATCH')
        self.chosen+=1
        return pos

    def raw(self, work, tape, reverse):
        require(len(work)==SIZE and reverse in (0,1) and 0<len(tape)<=8*12 and len(tape)%12==0,
                'TAPE_SHAPE')
        body=(c.c_ubyte*(SIZE-OFFSET)).from_buffer(work,OFFSET)
        packed=(c.c_ubyte*len(tape)).from_buffer_copy(tape)
        return self.exchange(body,len(body),packed,len(packed),reverse)

    def preview(self, source, tape, target, evaluate):
        # The caller has validated the source, program, destination and permitted support.
        work=bytearray(source)
        code=self.raw(work,tape,0)
        if code:
            require(work==source,'NONATOMIC_FAILURE')
            raise Rejected('HIA_FORWARD')
        self.forwards+=1
        try:
            require(digest(work)==target,'HIA_TARGET_MISMATCH')
            return evaluate(bytes(work))
        finally:
            require(self.raw(work,tape,1)==0 and work==source,'HIA_INVERSE')
            self.inverses+=1


def prepare_tape(source, target, support, expected_digest):
    require(len(source)==len(target)==SIZE and source[:OFFSET]==target[:OFFSET], 'HEADER_OR_LENGTH')
    before=struct.unpack_from('<2379I',source,OFFSET)
    after=struct.unpack_from('<2379I',target,OFFSET)
    changed=[i for i in range(WORDS) if before[i]!=after[i]]
    require(changed==[1610+j for j in support]+[2378],'WRITE_SCOPE')
    require(digest(target)==expected_digest,'CANDIDATE_PIN')
    return b''.join(struct.pack('<III',i,before[i],after[i]) for i in changed)
