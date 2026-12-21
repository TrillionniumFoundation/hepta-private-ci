"""Gzip byte streaming with durable prefixes; compression changes no F64 word."""
import zlib
class ForwardWriter:
 def __init__(self,out,name,record_bytes=400):
  self.out=out;self.name=name;self.z=zlib.compressobj(6,zlib.DEFLATED,31)
  self.rows=0;self.closed=False;self.record_bytes=record_bytes;out.start(name)
 def append(self,raw):
  if len(raw)!=self.record_bytes:raise ValueError("complete fixed-record stream")
  self.out.append(self.name,self.z.compress(raw));self.rows+=1
 def checkpoint(self):
  self.out.append(self.name,self.z.flush(zlib.Z_SYNC_FLUSH),True)
 def finish(self):
  if self.closed:return None
  self.out.append(self.name,self.z.flush(zlib.Z_FINISH),True)
  pin=self.out.finish(self.name);self.closed=True
  return {**pin,"uncompressed_bytes":self.rows*self.record_bytes,"rows":self.rows,"record_bytes":self.record_bytes}
