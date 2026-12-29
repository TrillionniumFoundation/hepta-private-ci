"""Pure in-memory proposal for the fixed six-to-five prototype edit."""
import hashlib
import resource
import struct
import sys

N = 81920
B = 2048


def need(ok):
    if not ok:
        raise ValueError("invalid prototype packet")


def propose(raw):
    need(len(raw)==32+56+N+6*B and raw[64:88]==b'hcsn.speech.row0.6to5.v1')
    child=bytearray(raw[88:88+N])
    six=raw[88+N:]
    need(hashlib.sha256(six).digest()==raw[32:64])
    values=struct.unpack('<1536q',six)
    need(all(0<=v<=2<<20 for v in values))
    for j in range(256):
        total,=struct.unpack_from('<q',child,j*8)
        need(sum(values[j::256])==total)
        replacement=((total-values[j])*6+2)//5
        struct.pack_into('<q',child,j*8,replacement)
    return child


if __name__=='__main__':
    message=sys.stdin.buffer.read(32+56+N+6*B+1)
    result=propose(message)
    header=hashlib.sha256(message).digest()+hashlib.sha256(result).digest()
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    sys.stdout.buffer.write(header+struct.pack('>Q',rss)+result)
