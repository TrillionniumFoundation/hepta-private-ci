"""Exact retained I/O and canary definitions from the qualified argmax worker."""
from pathlib import Path
import ctypes,hashlib,json,os,stat
PREFIX=b"\xd3"*32;SUFFIX=b"\x7b"*32

def need(ok,label):
    if not ok:raise ValueError(label)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

def unique(pairs):
    result={}
    for key,value in pairs:
        need(key not in result,'duplicate JSON key');result[key]=value
    return result

def parse(raw):return json.loads(raw,object_pairs_hook=unique)

def stable_read(path,maximum):
    path=Path(path);need(path.is_absolute() and path.resolve()==path,'absolute non-symlink path')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=maximum,'bounded single-link source')
        chunks=[];count=0
        while True:
            block=os.read(fd,min(65536,maximum+1-count))
            if not block:break
            count+=len(block);need(count<=maximum,'read bound');chunks.append(block)
        after=os.fstat(fd)
        fields=('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns','st_nlink')
        need(all(getattr(before,k)==getattr(after,k) for k in fields),'stable source descriptor')
        raw=b''.join(chunks);need(len(raw)==before.st_size,'complete source bytes');return raw
    finally:os.close(fd)

def write_new(path,raw,mode=0o600):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,mode)
    try:
        data=memoryview(raw)
        while data:
            count=os.write(fd,data);need(count>0,'output write');data=data[count:]
        os.fsync(fd)
    finally:os.close(fd)

def pin_read(root,pin,maximum=16<<20):
    rel=Path(pin['path']);need(not rel.is_absolute() and '..' not in rel.parts,'contained pin')
    raw=stable_read(root/rel,min(maximum,pin['bytes']))
    need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'frozen '+str(rel));return raw

class Guarded:
    def __init__(self,payload):
        self.size=len(payload);self.before=PREFIX+payload+SUFFIX
        self.array=(ctypes.c_ubyte*len(self.before)).from_buffer_copy(self.before)
        self.pointer=ctypes.addressof(self.array)+len(PREFIX)
    def all(self):return bytes(self.array)
    def data(self):return self.all()[len(PREFIX):len(PREFIX)+self.size]
    def canaries(self):
        raw=self.all();return raw[:len(PREFIX)]==PREFIX and raw[-len(SUFFIX):]==SUFFIX
