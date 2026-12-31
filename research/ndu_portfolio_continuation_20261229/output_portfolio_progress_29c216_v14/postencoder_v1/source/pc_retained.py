"""Producer-side finite tensor retention. No model invocation at import."""
import pc_contract as C
import pc_io as I

class Bundle:
 def __init__(self,writer,name,context):
  self.writer=writer;self.name=name;self.context=context
  self.parts=[];self.fields=[];self.names=set();self.size=0
 def add(self,name,tensor):
  import torch
  I.require(name not in self.names and type(name) is str and len(name.encode())<=96,'Unique bounded tensor field')
  I.require(tensor.dtype==torch.float32 and tensor.device.type=='cpu' and bool(torch.isfinite(tensor).all()),'Finite CPU F32')
  raw=tensor.detach().contiguous().numpy().tobytes(order='C')
  I.require(self.size+len(raw)<=C.MAX_TENSOR_BUNDLE_BYTES and len(self.fields)<C.MAX_TENSOR_FIELDS,'Whole tensor-bundle bound')
  row=dict(name=name,shape=list(tensor.shape),dtype='F32LE',offset=self.size,**I.pin(raw))
  self.parts.append(raw);self.fields.append(row);self.names.add(name);self.size+=len(raw)
  return raw
 def finish(self):
  raw=b''.join(self.parts);p=self.writer.put(self.name+'.raw',raw)
  desc=dict(schema=C.SCHEMA+'.tensor-bundle',context=self.context,raw=dict(path=self.name+'.raw',**p),fields=self.fields)
  self.writer.json(self.name+'.json',desc);return desc

class Meter:
 def __init__(self):self.phase=None;self.calls=[]
 def begin(self,name):
  I.require(self.phase is None and type(name) is str,'One explicit model phase');self.phase=name
 def end(self):I.require(self.phase is not None,'Active phase');self.phase=None
 def observe(self,label,x,w,y):
  I.require(self.phase is not None and len(self.calls)<2048,'Actual dense call inside bounded phase')
  I.require(x.ndim>=2 and w.ndim==2 and x.shape[-1]==w.shape[-1] and y.shape[-1]==w.shape[0],'Actual dense dimensions')
  positions=x.numel()//w.shape[1]
  self.calls.append(dict(sequence=len(self.calls),phase=self.phase,module=label,input_shape=list(x.shape),
   weight_shape=list(w.shape),output_shape=list(y.shape),macs=positions*w.shape[0]*w.shape[1]))
 def hook(self,label):
  def called(module,arguments,result):
   I.require(len(arguments)==1,'One Linear argument');self.observe(label,arguments[0],module.weight,result)
  return called
