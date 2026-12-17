"""Owned private whole-image swap with ordinary-exception inverse restoration.

Single owner, synchronous Python operation only. This is not hardware CAS,
cross-process atomic replacement, or crash/power-loss recovery.
"""
import hashlib
import os
from pathlib import Path
import stat

def need(ok,message):
    if not ok:
        raise ValueError(message)

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def image(fd,size):
    raw=os.pread(fd,size+1,0)
    need(len(raw)==size,"owned shadow extent changed; unknown image preserved")
    return raw

def write_all(fd,raw):
    position=0
    while position<len(raw):
        n=os.pwrite(fd,raw[position:],position)
        need(type(n) is int and 0<n<=len(raw)-position,"positive bounded private write")
        position+=n

def known_forward_prefix(current,original,candidate):
    if len(current)!=len(original) or len(original)!=len(candidate):
        return False
    old_seen=False
    for actual,old,new in zip(current,original,candidate,strict=True):
        if old==new:
            if actual!=old:
                return False
        elif actual==old:
            old_seen=True
        elif actual==new:
            if old_seen:
                return False
        else:
            return False
    return True

def cycle(path,original,candidate,callback):
    need(type(original) is bytes and type(candidate) is bytes
         and len(original)==len(candidate)>0,"complete same-extent owned images")
    p=Path(path)
    fd=os.open(p,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC)
    attempted=False;applied=False;restored=False;result=None
    try:
        st=os.fstat(fd);named=p.lstat()
        need(stat.S_ISREG(st.st_mode) and st.st_nlink==1
             and (st.st_dev,st.st_ino)==(named.st_dev,named.st_ino)
             and st.st_size==len(original),"owned single-link regular shadow")
        need(image(fd,len(original))==original,"private before-image condition")
        def same_owner():
            now=os.fstat(fd);named_now=p.lstat()
            need(now.st_nlink==1 and (now.st_dev,now.st_ino)==(st.st_dev,st.st_ino)
                 ==(named_now.st_dev,named_now.st_ino),
                 "owned shadow inode changed; unknown path preserved")
        try:
            same_owner()
            attempted=True
            write_all(fd,candidate)
            os.fsync(fd)
            observed=image(fd,len(original))
            need(observed==candidate,"private candidate write/readback")
            applied=True
            # Callback consumes the bytes actually read from this private image.
            result=callback(observed)
        finally:
            same_owner()
            current=image(fd,len(original))
            if current==original:
                restored=True
            elif attempted and known_forward_prefix(current,original,candidate):
                write_all(fd,original)
                os.fsync(fd)
                need(image(fd,len(original))==original,"private inverse write/readback")
                restored=True
            else:
                raise ValueError("unknown private image preserved; inverse refused")
        same_owner()
        need(applied and restored,"completed apply/callback/inverse")
        return result,{"source":identity(original),"candidate":identity(candidate),
                       "restored":identity(image(fd,len(original))),
                       "applied":applied,"inverse_restored":restored,
                       "single_owner_synchronous_scope":True,
                       "crash_atomicity_claimed":False}
    finally:
        os.close(fd)
