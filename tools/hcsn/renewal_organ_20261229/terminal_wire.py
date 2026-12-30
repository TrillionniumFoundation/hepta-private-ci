"""Two 64-word HCSN layouts with exactly 192 bytes including erasure parity."""
from functools import reduce
from operator import xor
from struct import pack,unpack
from zlib import crc32
import numpy as np

Q=1<<24
MID=7*Q//16
SHIFT=1<<21
TYPE={'image':33,'speech':34}

def need(v,k):
    if not v:raise ValueError(k)

def lanes(b):
    need(type(b)==bytes and len(b)%3==0,'framing')
    return [int.from_bytes(b[i:i+3],'little') for i in range(0,len(b),3)]

def join(q):
    return b''.join(x.to_bytes(3,'little') for x in q)

def send(a,kind,index):
    a=np.asarray(a)
    need(kind in TYPE and type(index)==int and 0<=index<65536,'header')
    need(a.shape==(64,) and a.dtype.kind=='i','signed 64 words')
    need(a.min()>=MID-SHIFT and a.max()<MID+SHIFT,'22 bits')
    x=sum((int(w)-MID+SHIFT)<<(22*i) for i,w in enumerate(a))
    payload=x.to_bytes(176,'little')+pack('<BH',TYPE[kind],index)
    body=lanes(payload+pack('<I',crc32(payload)))
    need(len(body)==61,'layout')
    return join(body+[reduce(xor,body[j%3::3]) for j in (61,62,63)])

def recover(data,missing=()):
    need(type(data)==bytes and len(data)==192,'packet size')
    bad=tuple(missing)
    need(len(bad)<=3 and all(type(i)==int and 0<=i<64 for i in bad)
        and len({i%3 for i in bad})==len(bad),'erasure pattern')
    a=lanes(data)
    for i in bad:
        a[i]=0
        a[i]=reduce(xor,a[i%3::3])
    need(all(reduce(xor,a[j::3])==0 for j in range(3)),'parity')
    return join(a)

def receive(data,kind,index,missing=()):
    need(kind in TYPE and type(index)==int and 0<=index<65536,'expected header')
    code=recover(data,missing)
    body=code[:179]
    need(crc32(body)==int.from_bytes(code[179:183],'little'),'checksum')
    need(unpack('<BH',body[176:])==(TYPE[kind],index),'wrong stream or position')
    x=int.from_bytes(body[:176],'little')
    return np.array([((x>>(22*i))&((1<<22)-1))+MID-SHIFT for i in range(64)],dtype='<i8')

def check_packet(data,a,kind,index,full_bits):
    need(np.array_equal(a,receive(data,kind,index)),'decode')
    count=0
    for size in (1,2,3):
        for i in range(65-size):
            b=data[:3*i]+bytes(3*size)+data[3*(i+size):]
            # Equal recovered packet bytes imply equal state with the same decoder.
            need(recover(b,range(i,i+size))==data,'burst failed')
            count+=1
    def reject(*args):
        try:receive(*args)
        except ValueError:return
        raise ValueError('invalid packet accepted')
    reject(data,'speech' if kind=='image' else 'image',index)
    reject(data,kind,(index+1)%65536)
    reject(data,kind,index,[1,4])
    reject(data[:-1],kind,index)
    mask=index%64
    b=bytearray(data)
    b[3*mask]^=1
    reject(bytes(b),kind,index)
    for i in range(63):
        j=3*i
        if data[j:j+3]!=data[j+3:j+6]:
            reject(data[:j]+data[j+3:j+6]+data[j:j+3]+data[j+6:],kind,index)
            break
    else:raise ValueError('constant packet, cannot exercise swap')
    # Force parity to match while leaving the protected checksum wrong.
    b=bytearray(data)
    b[0]^=1
    b[9]^=1
    need(recover(bytes(b))==bytes(b),'two errors must pass parity')
    reject(bytes(b),kind,index)
    if full_bits:
        for i in range(192*8):
            b=bytearray(data)
            b[i//8]^=1<<(i%8)
            reject(bytes(b),kind,index)
    return dict(burst_recovered=count,additional_bit_rejections=1536*int(full_bits),
                header_rejections=2,malformed_rejections=2,corruption_rejections=3)

if __name__=='__main__':
    for i,k in enumerate(TYPE):
        a=np.arange(64,dtype=np.int64)*65535+MID-SHIFT
        b=send(a,k,i)
        print(k,check_packet(b,a,k,i,True))
