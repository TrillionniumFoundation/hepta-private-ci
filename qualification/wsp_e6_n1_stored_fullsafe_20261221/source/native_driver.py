"""Bounded existing-ELF calls; raw buffers and floating environment are retained."""
import ctypes
import os
import struct
import time
from pathlib import Path
from io_support import Guarded,canonical,need,pin_read,sha,stable_read,write_new


def persist(path,raw):
    write_new(path,raw)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)


class Journal:
    def __init__(self,output,caps):
        self.output=output;self.caps=caps;self.counts={k:0 for k in caps}
        persist(output/'ATTEMPTS.jsonl',b'')
    def save(self,name,value):
        raw=value if isinstance(value,bytes) else canonical(value)+b'\n'
        persist(self.output/name,raw)
        return {'path':name,'bytes':len(raw),'sha256':sha(raw)}
    def event(self,phase,**extra):
        with (self.output/'ATTEMPTS.jsonl').open('ab') as f:
            f.write(canonical({'phase':phase,'counts':dict(self.counts),**extra})+b'\n')
            f.flush();os.fsync(f.fileno())
    def bump(self,key,phase,**extra):
        need(type(self.counts[key]) is int and self.counts[key]<self.caps[key],'counter cap '+key)
        self.counts[key]+=1;self.event(phase,**extra)


class Environment:
    def __init__(self,journal):
        self.j=journal;self.j.bump('libc_handles','libc_handle_intent')
        self.libc=ctypes.CDLL(None)
        self.getter=self.libc.fegetenv;self.setter=self.libc.fesetenv
        self.getter.argtypes=self.setter.argtypes=[ctypes.c_void_p]
        self.getter.restype=self.setter.restype=ctypes.c_int
    def get(self):
        raw=(ctypes.c_ubyte*32)();self.j.bump('fenv_get_started','fenv_get_intent')
        status=self.getter(ctypes.addressof(raw));self.j.bump('fenv_get_returned','fenv_get_return',status=status)
        need(status==0,'fegetenv status');return bytes(raw)
    def restore(self,before):
        raw=(ctypes.c_ubyte*32).from_buffer_copy(before)
        self.j.bump('fenv_set_started','fenv_set_intent')
        status=self.setter(ctypes.addressof(raw));self.j.bump('fenv_set_returned','fenv_set_return',status=status)
        need(status==0,'fesetenv status')


def sentinel(kind,size):
    if kind=='a5':return b'\xa5'*size
    need(kind=='r4-pattern','known sentinel')
    return bytes((37*i+165)&255 for i in range(size))


def accept_output(case,status,raw,expected,header):
    need(type(status) is int and len(raw)==case['output_bytes'],'native return shape')
    normalized=bytearray(raw);mode=case['output_mode'];steps=None
    if mode in ('box_full','box_empty') and status==case['expected_status']:
        steps=struct.unpack_from('<Q',raw,232)[0]
        need(0<steps<=96*case['physical_rows'],'bounded three rank searches')
    if mode=='box_full':
        struct.pack_into('<Q',normalized,232,0)
        ok=bytes(normalized)==expected
    elif mode=='box_empty':
        ok=(expected==b'\0'*8 and raw[:8]==expected and struct.unpack_from('<Q',raw,8)[0]==2
            and raw[512:768]==header)
    elif mode in ('r4_full','sentinel'):
        ok=raw==expected
    else:raise ValueError('frozen output mode')
    need(status==case['expected_status'] and ok,'complete native output contract')
    if mode=='r4_full':
        need(struct.unpack_from('<Q',raw,16)[0]==196,'full196 completion')
        need(struct.unpack_from('<Q',raw,40)[0]==int(case['within']),'independent radius predicate')
    return {'output_contract_pass':True,'search_steps':steps,'full_expected_bytes_compared':mode!='box_empty'}


class NativeSet:
    def __init__(self,root,kernels,journal):
        self.root=root;self.j=journal;self.env=Environment(journal);self.handles={};self.functions={}
        need(ctypes.sizeof(ctypes.c_void_p)==ctypes.sizeof(ctypes.c_long)==8,'LP64 ABI')
        for name,spec in kernels.items():
            pin_read(root,spec['file']);self.j.bump('elf_load_started','ELF_load_intent',kernel=name)
            handle=ctypes.CDLL(str(root/spec['file']['path']),mode=os.RTLD_NOW|os.RTLD_LOCAL)
            fn=getattr(handle,spec['export']);fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64]*3;fn.restype=ctypes.c_uint64
            self.handles[name]=handle;self.functions[name]=fn
            self.j.bump('elf_load_returned','ELF_load_return',kernel=name)

    def call(self,case):
        j=self.j;wire=pin_read(self.root,case['wire']);header=pin_read(self.root,case['header'])
        expected=pin_read(self.root,case['expected']);prefix=case['id']
        a,b,o=Guarded(wire),Guarded(header),Guarded(sentinel(case['sentinel'],case['output_bytes']))
        ranges=sorted((v.pointer,v.pointer+v.size) for v in (a,b,o))
        need(all(v.pointer%8==0 for v in (a,b,o)) and all(ranges[i][1]<=ranges[i+1][0] for i in (0,1)),'aligned disjoint buffers')
        for label,v in [('wire',a),('header',b),('output',o)]:j.save(prefix+'.'+label+'.before.bin',v.all())
        before=self.env.get();j.bump('native_started','native_intent',case=prefix,kernel=case['kernel'],wire_sha256=sha(wire))
        start=time.monotonic();status=int(self.functions[case['kernel']](a.pointer,a.size,b.pointer,b.size,o.pointer,o.size))
        elapsed=time.monotonic()-start;j.bump('native_returned','native_return',case=prefix,status=status)
        after=self.env.get();self.env.restore(before);restored=self.env.get()
        raw=o.data()
        for label,v in [('wire',a),('header',b),('output',o)]:j.save(prefix+'.'+label+'.after.bin',v.all())
        j.save(prefix+'.output.bin',raw)
        control=lambda v:(v[:2],v[28:32])
        record={'id':prefix,'kernel':case['kernel'],'status':status,'output_sha256':sha(raw),
                'native_wall_seconds':elapsed,'fenv_hex':[v.hex() for v in (before,after,restored)],
                'controls_equal':control(before)==control(after)==control(restored),
                'input_unchanged':a.all()==a.before and b.all()==b.before,
                'canaries_unchanged':all(v.canaries() for v in (a,b,o))}
        j.save(prefix+'.native_return.json',record)
        need(record['controls_equal'] and record['input_unchanged'] and record['canaries_unchanged'],'native memory/environment contract')
        verdict=accept_output(case,status,raw,expected,header)
        if case['output_mode']=='sentinel':need(o.all()==o.before,'complete rejected buffer unchanged')
        j.save(prefix+'.accepted.json',{**record,**verdict,'passed':True})
        return raw
