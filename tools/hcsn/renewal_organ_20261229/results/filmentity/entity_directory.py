"""Recreate the public central directory locally for the prefix diagnostic."""
from pathlib import Path
import hashlib,os,sys,struct
def copy(bank,dest):
    with bank.open('rb')as f:
        f.seek(-65536,2);tail=f.read()
        i=tail.rfind(b'PK\x05\x06')
        if i<0:raise ValueError('directory')
        n,length,start=struct.unpack_from('<HII',tail,i+10)
        if n!=43234 or length!=2669398:raise ValueError('layout')
        f.seek(start);raw=f.read(length)
    if hashlib.sha256(raw).hexdigest()!='d9c9e4dff34a6f698b59cb89a736071c79a368b57ffd4f25db42baf86d54d855':
        raise ValueError('identity')
    with dest.open('xb')as f:f.write(raw)
if __name__=='__main__':
    os.umask(0o077);copy(*map(Path,sys.argv[1:]))
