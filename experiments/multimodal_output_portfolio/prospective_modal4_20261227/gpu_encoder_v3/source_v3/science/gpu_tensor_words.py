"""Complete tensor values for the fresh encoder; no pickle or object restoration."""
from collections.abc import Mapping
import dataclasses
import sys
from hashlib import sha256

def tensor_words(value,torch,np,seen=None):
    if seen is None:seen=set()
    if value is None or type(value) in (bool,int,float,str,bytes):return value
    if torch.is_tensor(value):
        t=value.detach()
        # Each return reads all its bytes. Object identity never skips tensor data.
        if t.layout!=torch.strided:raise TypeError("Dense strided tensor return profile")
        packed=t.cpu().contiguous()
        data=packed.reshape(-1).view(torch.uint8).numpy().tobytes(order="C")
        return {"kind":"torch-tensor-values-v1","dtype":str(t.dtype),
                "shape":tuple(t.shape),"stride":tuple(t.stride()),"device":str(t.device),
                "layout":str(t.layout),"byteorder":sys.byteorder,"contiguous_value_bytes":data,
                "nbytes":len(data),"sha256":sha256(data).hexdigest()}
    if type(value) is np.ndarray:
        if value.dtype.hasobject or value.dtype.fields is not None:raise TypeError("Numeric unstructured NumPy values only")
        return {"kind":"numpy-values-v1","dtype":value.dtype.str,"shape":value.shape,
                "value_bytes":value.tobytes(order="C")}
    key=id(value)
    if key in seen:raise ValueError("Cyclic encoder return is outside this profile")
    seen.add(key)
    try:
        if type(value) in (list,tuple):
            return tuple(tensor_words(v,torch,np,seen) for v in value)
        if dataclasses.is_dataclass(value):
            return {"kind":type(value).__module__+"."+type(value).__qualname__,
                "fields":{f.name:tensor_words(getattr(value,f.name),torch,np,seen)
                          for f in dataclasses.fields(value)}}
        if isinstance(value,Mapping):
            if any(type(k) is not str for k in value):raise ValueError("Named return fields")
            return {k:tensor_words(v,torch,np,seen) for k,v in value.items()}
        if type(value).__module__.startswith("PIL.") and hasattr(value,"tobytes"):
            return {"kind":"pillow-image-values-v1","mode":value.mode,
                    "size":tuple(value.size),"bytes":value.tobytes()}
        raise TypeError("Unsupported encoder value type: "+type(value).__module__+"."+type(value).__qualname__)
    finally:seen.remove(key)

def tensor_byte_count(words):
    if type(words) is dict:
        if words.get("kind") in ("torch-tensor-values-v1","numpy-values-v1"):
            raw=words.get("contiguous_value_bytes",words.get("value_bytes"))
            return len(raw)
        return sum(tensor_byte_count(v) for v in words.values())
    if type(words) in (tuple,list):return sum(tensor_byte_count(v) for v in words)
    return 0

class ReturnedCalls:
    def __init__(self,store,check,torch,np):
        self.store,self.check,self.torch,self.np=store,check,torch,np
        self.sequence=0;self.counts={};self.return_tensor_bytes={}
    def call(self,role,request,invoke):
        self.check();self.sequence+=1;number=self.sequence
        row=self.counts.setdefault(role,{"attempted":0,"returned":0,"retained":0})
        request_name="encoder_request_%06d"%number
        self.store.capture(request_name,request)
        self.store.event("encoder_call_intent",{"id":number,"role":role,"request_capture":request_name})
        self.check()
        self.store.reserve({"processor":16<<20,"input_to_cuda":16<<20,"model_forward":4<<20,"pooling":65536}[role])
        row["attempted"]+=1
        try:value=invoke()
        except BaseException as exc:
            self.store.capture("encoder_exception_%06d"%number,
                {"id":number,"role":role,"type":type(exc).__name__,"message":str(exc),"counts":self.counts})
            raise
        row["returned"]+=1
        # A deadline is not allowed to discard this completed return.
        words=tensor_words(value,self.torch,self.np)
        self.store.capture("encoder_return_%06d_%s"%(number,role),
                           {"id":number,"role":role,"value":words})
        row["retained"]+=1
        nbytes=tensor_byte_count(words)
        self.return_tensor_bytes[role]=self.return_tensor_bytes.get(role,0)+nbytes
        cap={"processor":16*1024**2,"input_to_cuda":16*1024**2,"model_forward":4*1024**2,"pooling":65536}[role]
        if nbytes>cap:raise ValueError("Completed return saved but accepted tensor byte layout exceeded")
        return value
