"""Split first-layer sums. No activation before the reduction."""
import numpy as np

from ..model import check


LEVELS = tuple(tuple((i+j,i) for i in range(0,8,j*2)) for j in (1,2,4))
STAR = (tuple((i,0) for i in range(1,8)),)
BITS = (4,8,12,16)


def parts(x,p):
    # Sender, batch, local column.
    v = x.reshape(-1,40,8).transpose(2,0,1).copy()
    w = p["w"].reshape(40,8,5).transpose(1,0,2).copy()
    return v,v@w


def wire(x):
    check(x.dtype in (np.float32,np.float64) and x.shape[1:]==(5,),"payload")
    fmt = x.dtype.newbyteorder("<")
    raw = x.astype(fmt,copy=False).tobytes()
    return np.frombuffer(raw,fmt).reshape(x.shape),len(raw)


def reduce(values,rounds):
    slots = list(values)
    total = 0
    for level in rounds:
        for src,dst in level:
            check(slots[src] is not None and slots[dst] is not None,"broken tree")
            msg,size = wire(slots[src])
            slots[dst] = slots[dst]+msg
            slots[src] = None
            total += size
    check(all(a is None for a in slots[1:]) and slots[0] is not None,"missing branch")
    return slots[0],total


def forward(x,p,rounds=LEVELS):
    local,values = parts(x,p)
    root,size = reduce(values,rounds)
    score,a,h = readout(root,p)
    return score,(local,a,h),size


def readout(root,p):
    a = np.tanh(root+p["b"])
    h = np.tanh(a@p["u"]+p["c"])
    return h@p["r"]+p["o"],a,h


def backward(p,tape,score,y):
    local,a,h = tape
    g = (1/(1+np.exp(-score))-y)/len(y)
    d = dict(o=g.sum(keepdims=True),r=h.T@g)
    dh = g[:,None]*p["r"]*(1-h*h)
    d.update(u=a.T@dh,c=dh.sum(axis=0))
    da = (dh@p["u"].T)*(1-a*a)
    d["b"] = da.sum(axis=0)
    delta = [da]+[None]*7
    total = 0
    for level in reversed(LEVELS):
        for dst,src in level:
            delta[dst],size = wire(delta[src])
            total += size
    # Each endpoint only uses its own block and the received derivative.
    d["w"] = (local.transpose(0,2,1)@np.stack(delta)).transpose(1,0,2).reshape(320,5)
    return d,total


def encode(code,n):
    check(n in BITS and code.ndim==2 and code.shape[1]==5 and
          code.dtype.kind=="i" and np.all(code>-(1<<(n-1))) and np.all(code<(1<<(n-1))),"signed range")
    bits = ((code.astype(np.int32)[:,:,None]>>np.arange(n))&1).astype(np.uint8)
    packed = np.packbits(bits.reshape(len(code),-1),axis=1,bitorder="little")
    return packed.tobytes()


def decode(raw,n,batch):
    width = (5*n+7)//8
    check(n in BITS and len(raw)==batch*width and batch>0,"size")
    frame = np.frombuffer(raw,np.uint8).reshape(batch,width)
    bits = np.unpackbits(frame,axis=1,bitorder="little")
    check(not np.any(bits[:,5*n:]),"bad padding")
    value = bits[:,:5*n].reshape(batch,5,n)@(1<<np.arange(n))
    shift = 1<<(n-1)
    check(np.all(value!=shift),"reserved code")
    return ((value+shift)%(2*shift))-shift


def limits(values):
    hi = np.quantile(np.abs(values[1:].astype(float)),.999,axis=1,method="linear")
    return np.where(hi==0,1.,hi)


def quantized(values,p,hi,n):
    check(values.dtype==np.float64 and np.all(hi>0) and hi.shape==(7,5),"precision")
    sev = 2**(n-1)-1
    step = hi/sev
    root = values[0].copy()
    clip = np.maximum(np.abs(values[1:])-hi[:,None,:],0)
    size = 0
    for s,val in enumerate(values[1:]):
        q = np.rint(np.clip(val/step[s],-sev,sev)).astype(np.int32)
        raw = encode(q,n)
        got = decode(raw,n,len(q))
        check(np.array_equal(q,got),"wire mismatch")
        size += len(raw)
        root += got*step[s]
    # Propagate absolute input-coordinate errors through two tanh layers and sigmoid.
    err = clip.sum(axis=0)+.5*step.sum(axis=0)
    radius = np.minimum(1.,.25*(err@np.abs(p["u"])@np.abs(p["r"])))
    return readout(root,p)[0],size,radius,int(np.count_nonzero(clip))
