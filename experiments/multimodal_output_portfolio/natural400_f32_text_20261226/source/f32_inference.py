"""Actual F32 operations and original hard-text rules, in an explicit new dtype profile."""
import hashlib
import numpy as np
import memory_codec as memory
import neural_media_codecs as codec

def matmul_f32(x,w):
    if (x.dtype.str!="<f4" or w.dtype.str!="<f4" or x.shape!=(8,16)
            or w.shape!=(16448,16)):
        raise ValueError("Actual float32 text matrix inputs")
    return np.matmul(x,w.T)

def bias_add_f32(dot,bias):
    if dot.dtype.str!="<f4" or dot.shape!=(8,16448) or bias.dtype.str!="<f4" or bias.shape!=(16448,):
        raise ValueError("Actual float32 dot and bias")
    out=np.empty((8,16448),dtype="<f4")
    np.add(dot,bias,out=out)
    return out.reshape(8,64,257)

def argmax_ascii(logits):
    if (type(logits) is not np.ndarray or logits.dtype.str!="<f4"
            or logits.shape!=(8,64,257) or not np.isfinite(logits).all()):
        raise ValueError("Complete finite actual F32 text logits")
    return 33+np.argmax(logits[:,:,33:127],axis=2)

def check_return(array,shape,dtype):
    if type(array) is not np.ndarray or array.shape!=shape or array.dtype.str!=dtype or not np.isfinite(array).all():
        raise ValueError("Actual retained inference return dtype/shape/finite")
    array.flags.writeable=False

def compose_text(item,winners):
    if type(item) is not memory.Memory or item.mode!=0 or winners.shape!=(64,):
        raise ValueError("Only original observed text memory and complete row winners")
    values=list(item.values)
    for offset in item.missing:
        code=int(winners[offset])
        if not 33<=code<=126:raise ValueError("Fixed ASCII output set")
        values[offset]=code
    raw=memory.serialize_integers(0,tuple(values))
    decoded=codec.decode(0,raw)
    memory.assert_visible(item,decoded)
    return {"payload":raw,"decoded":decoded,"missing":item.missing,
            "visible_samples":item.visible_count,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "target_accesses":0,"dtype_profile":"F32 new profile; original F64 checked API not invoked"}

class Observe:
    def __init__(self,meter):
        self.meter=meter;self.originals=[]
    def bind(self,owner,name,label):
        original=getattr(owner,name)
        def wrapped(*args,**kwargs):return self.meter.call(label,original,*args,**kwargs)
        self.originals.append((owner,name,original));setattr(owner,name,wrapped)
    def __enter__(self):
        for row in ((memory,"admit","memory_admit"),(memory,"serialize_integers","serialize_text"),
                    (codec,"decode","decode_text"),(memory,"assert_visible","assert_visible")):
            self.bind(*row)
        return self
    def __exit__(self,*exc):
        for owner,name,original in reversed(self.originals):setattr(owner,name,original)
        self.originals.clear()
        return False
