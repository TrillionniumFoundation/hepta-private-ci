"""HIA software binary64 score, path and frame arithmetic. No token or table I/O."""
import struct,hashlib
import numpy as np
def check(ok,why):
    if not ok:raise ValueError(why)
def sha(x):return hashlib.sha256(x).hexdigest()
def word(x):return struct.unpack('<Q',struct.pack('<d',x))[0]
def fp(i):return struct.unpack('<d',struct.pack('<Q',i))[0]
ONE=word(1.)
NIL=word(-np.inf)
def order(x):
    # Increasing unsigned rank of binary64, treating both signed zeroes equally.
    h=1<<63
    return h-(x-h) if x>=h else h+x
class Kernel:
    def __init__(self,src,binary,tmp):
        from hia_kernel import NativeAffineStep
        for n in ('build.json','affine_step.hepta'):
            (tmp/n).write_bytes((src/n).read_bytes())
        (tmp/'affine_step.so').write_bytes(binary.read_bytes())
        self.engine=NativeAffineStep(tmp)
        self.raw=self.engine.ready
        self.stats=dict(mac_calls=0,bias_adds=0,path_adds=0,viterbi_duels=0,word_appends=0,hdiff_adds=0)
        vals=[-np.inf,-1.,-2.**-1074,-0.,0.,2.**-1074,1.]
        for x in vals:
            for y in vals:
                check((order(word(x))>order(word(y)))==(x>y),'signed rank')
    def add(self,a,b):
        return self.raw(a,ONE,b)
    def path(self,a,b):
        if a==NIL:return NIL
        if b==0:return a
        self.stats['path_adds']+=1
        return self.raw(a,ONE,b)
    def diff(self,x,y):
        check(x.shape==y.shape and float(abs(x).max())<2.**500 and float(abs(y).max())<2.**500,"finite difference")
        x,y=[np.ascontiguousarray(v,dtype='<f8').view('<u8').reshape(-1).tolist()for v in (x,y)]
        self.stats['hdiff_adds']+=len(x)
        return np.asarray([self.add(a,b^(1<<63))for a,b in zip(x,y)],dtype='<u8').view('<f8')
    def frames(self,x,w):
        check(x.ndim==2 and x.shape[1]<=1024 and w.ndim==2 and x.shape[1]+1==w.shape[1]
               and float(np.abs(x).max())<=2.**200 and float(np.abs(w).max())<=2.**200,'finite dot bound')
        a=np.ascontiguousarray(x,dtype='<f8').view('<u8').tolist()
        b=np.ascontiguousarray(w,dtype='<f8').view('<u8').tolist()
        out=np.empty((len(a),len(b)),dtype='<u8')
        self.stats['mac_calls']+=len(a)*len(b)*len(a[0])
        self.stats['bias_adds']+=len(a)*len(b)
        for i,z in enumerate(a):
            for j,y in enumerate(b):
                acc=0
                for f,v in zip(z,y[:-1],strict=True):acc=self.raw(f,v,acc)
                out[i,j]=self.add(acc,y[-1])
        return out.view('<f8')
    def search(self,e,leave,gaps):
        from six_states import BASE,SLOT,W
        t,w,h=e.shape
        leave=np.asarray(leave,dtype="<f8");gaps=np.asarray(gaps,dtype="<f8")
        check(leave.shape==(W,)and gaps.shape==(2,7),"transitions")
        check(w==W and h>=1 and t<=2**20 and np.abs(e).max()<2.**500 and 0<leave.min()<=leave.max()<1 and 0<gaps.min()<=gaps.max()<1,'emissions')
        tick=np.ascontiguousarray(e,dtype='<f8').view('<u8').tolist()
        def log(v,yes=True):return (np.log(v)if yes else np.log1p(-v)).view('<u8').tolist()
        advance=log(leave);stay=log(leave,False)
        yes,stop=log(gaps);no,keep=log(gaps,False)
        nil=(word(-np.inf),0)
        gap=[nil]*7;cut=[(0,0)]+[nil]*6
        state=[[nil]*h for _ in range(W)]
        def choose(p,a,q,b,z=0):
            self.stats['viterbi_duels']+=1
            x=self.path(p[0],a)
            y=self.path(q[0],b)
            k,u=(y,q[1]) if order(y)>order(x) else (x,p[1])
            return self.path(k,z),u
        for frame in tick:
            ready=[choose(cut[k],no[k],gap[k],stop[k])for k in range(7)]
            gap=[choose(gap[k],keep[k],cut[k],yes[k])for k in range(7)]
            cut=[nil]*7
            for i in range(W):
                g=int(SLOT[i]);score,path=ready[g]
                prev=(score,path*32+i-int(BASE[g]))
                self.stats['word_appends']+=1
                prior=0
                for j in range(h):
                    old=state[i][j]
                    state[i][j]=choose(old,stay[i],prev,prior,frame[i][j])
                    prev,prior=old,advance[i]
                cut[g+1]=choose(cut[g+1],0,state[i][-1],advance[i])
        end,path=choose(cut[6],no[6],gap[6],stop[6])
        value=fp(end)
        return ([(path>>k)&31 for k in (25,20,15,10,5,0)]if np.isfinite(value)else[-1]*6),value
