"""Load the installed LibreOfficeKit C ABI subset. Inputs always generated locally."""
import ctypes as C,os,time,sys
from pathlib import Path
P,I,S,B,U,Z=C.c_void_p,C.c_int,C.c_char_p,C.c_bool,C.c_ubyte,C.c_size_t
def require(x,msg):
    if not x:raise ValueError(msg)
class Service:
    def __init__(self,ptr):
        require(ptr,'missing interface')
        self.ptr=ptr
        self.ops=C.cast(ptr,C.POINTER(C.POINTER(P))).contents
        self.n=C.cast(self.ops,C.POINTER(Z))[0]
    def f(self,index,out,*params):
        require(0<index and (index+1)*C.sizeof(P)<=self.n and self.ops[index],'method unavailable')
        fn=C.CFUNCTYPE(out,P,*params)(self.ops[index])
        return lambda *args:fn(self.ptr,*args)
    def close(self):
        self.f(1,None)()
class Server(Service):
    def __init__(self,root,office):
        lib=C.CDLL(str(office/'libsofficeapp.so'),mode=C.RTLD_GLOBAL)
        init=lib.libreofficekit_hook_2
        init.argtypes=[S,S];init.restype=P
        profile=root/'profile'
        profile.mkdir(mode=0o700)
        super().__init__(init(os.fsencode(office),profile.as_uri().encode()))
    def load(self,path):
        return Book(self.f(2,P,S)(path.as_uri().encode()))
class Book(Service):
    def __init__(self,ptr):
        super().__init__(ptr)
        require(self.f(3,I)()==1,'not a spreadsheet')
        self.f(13,None,S)(b'{}')
        self.mode=self.f(11,I)()
        require(self.mode in [0,1],'pixel mode')
    def draw(self,w,h,scale=15):
        img=(U*(4*w*h))()
        self.f(10,None,P,I,I,I,I,I,I)(img,w,h,0,0,w*scale,h*scale)
        return bytes(img)
    def undo(self):
        self.f(17,None,S,S,B)(b'.uno:Undo',b'{}',False)
    def save(self,path):
        require(not path.exists(),'no overwrite')
        require(self.f(2,I,S,S,S)(path.as_uri().encode(),b'xlsx',None)==1,'cannot save')
