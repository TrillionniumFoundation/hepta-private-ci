"""Pure standard library wrapper for transfer's two HIA modules and C tree loop."""
from wire import *
import ctypes as ct,struct,hashlib
class Engine:
    def __init__(self,root,name):
        root=Path(root)
        files=json.loads((root/'build.json').read_text())['files']
        for f in ['buy.so','compareedge.so','walk.so',name+'.tree']:
            assert hashlib.sha256((root/f).read_bytes()).hexdigest()==files[f]['sha']
        self.buy=ct.CDLL(str(root/'buy.so')).buy
        self.edge=ct.CDLL(str(root/'compareedge.so')).compareedge
        self.run=ct.CDLL(str(root/'walk.so')).run
        for op in (self.buy,self.edge):
            op.argtypes=[ct.c_int64,ct.c_int64];op.restype=ct.c_int64
        P=ct.c_void_p;I=ct.c_int
        self.run.argtypes=[P,P,P,I,I,P,I,ct.c_double,P,P];self.run.restype=I
        raw=(root/(name+'.tree')).read_bytes()
        trees,count,border,initial=struct.unpack_from('<iiqd',raw)
        assert len(raw)==24+32*count+8*trees
        self.mem=ct.create_string_buffer(raw)
        base=ct.addressof(self.mem)+24
        self.args=(base,base+24*count,base+32*count,trees,count)
        self.z=(ct.c_double*32)()
        self.initial=initial;self.border=border
    def __call__(self,row):
        gap,n=struct.unpack_from('<ii',row)
        assert len(row)==8+128*n and 1<=n<=32
        query=self.buy(gap,self.border+1)
        assert query in (0,1)
        if not query:return b'\0\0'
        # Keep the bytes alive across the native call, pass the feature body at byte eight.
        ptr=ct.cast(ct.c_char_p(row),ct.c_void_p).value+8
        rc=self.run(*self.args,ptr,n,self.initial,self.z,self.edge)
        assert rc==0
        return bytes((max(range(n),key=self.z.__getitem__),1))
def worker(fd,d,key):
    sock=socket.socket(fileno=int(fd))
    engine=Engine(d,key)
    send(sock,b'R')
    while True:
        msg=sock.recv(8192)
        if not msg or msg==b'!':
            break
        if msg==b'?':
            send(sock,encode(sample()));continue
        enter=clock()
        out=engine(msg)
        finish=clock()
        send(sock,out+struct.pack('<QQ',enter,finish))
if __name__=='__main__':
    worker(*sys.argv[1:])
