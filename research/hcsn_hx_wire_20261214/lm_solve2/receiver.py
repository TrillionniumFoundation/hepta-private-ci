"""Receiver linearized at the resting margin, with a separate exact output decoder."""
from local import channels, Decoder, train, D, T, B, np, HERE
import ctypes as ct
from tempfile import TemporaryDirectory
import subprocess


class Receiver(Decoder):
    def __init__(self,mode="put",linear=True):
        table,_,force=channels("put" if mode=="no_put" else mode)
        dc,dp=force(.32)[2:]
        if mode=="no_put":
            table[0][:,4:]=0.
            table=(table[0],table[1],0.)
            dp=0.
        super().__init__(table)
        self.lag=.62-.38*(.8*dc+.65*dp) if linear else .62
        self.eta=.152*.65*dp if linear else 0.
        with TemporaryDirectory(dir=HERE) as tmp:
            so=HERE/tmp/"equal.so"
            subprocess.run(["c++",*train.FLAGS,str(HERE/"receiver.cpp"),"-o",str(so)],check=True)
            self.rec=ct.CDLL(str(so))
        a=np.ctypeslib.ndpointer(np.float64,flags=("C_CONTIGUOUS","ALIGNED"))
        f=ct.c_double
        self.rec.send.argtypes=[ct.c_int,a,a,a,f,f,f,f,a,a,a,a]
        self.rec.send.restype=ct.c_int
        self.rec.pull.argtypes=[ct.c_int,a,a,a,a,f,f,a,a]
        self.rec.pull.restype=None

    def forward(self,x,w):
        n=len(x)
        if not (x.shape==(n,T,D) and 1<=n<=B and w.shape==(D,D)):
            raise ValueError("receiver dimensions")
        m,key=np.empty_like(x),np.empty_like(x)
        count=np.zeros(1)
        tape=np.empty((*x.shape,3))
        if self.rec.send(n,x,w,self.table,self.c0,self.p0,self.lag,self.eta,m,key,tape,count):
            raise FloatingPointError("wire left the interpolation domain")
        drive,slopes=self.receive(m)
        return drive,(key,tape,slopes),int(count[0]),m

    def move(self,name,x,w,dy=None,tape=None):
        if name!="decode":
            raise ValueError(name)
        if dy is None:
            return self.forward(x,w)[:3]
        key,saved,slopes=tape
        n=len(x)
        if (x.shape!=(n,T,D) or not 1<=n<=B or key.shape!=x.shape or saved.shape!=(*x.shape,3)
                or dy.shape!=x.shape or w.shape!=(D,D)):
            raise ValueError("receiver reverse dimensions")
        dm=self.reverse(dy,slopes)
        dx=np.empty_like(x)
        dw=np.zeros_like(w)
        self.rec.pull(n,w,saved,key,dm,self.lag,self.eta,dx,dw)
        return dx,dw
