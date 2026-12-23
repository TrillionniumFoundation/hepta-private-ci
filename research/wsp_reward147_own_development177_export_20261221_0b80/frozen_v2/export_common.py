"""Bounded exact saved-data verification; no model or numerical library imports."""
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,io,json,math,os,re,struct,time,zlib

MAX_BITS=16384
PRE_BITS=32770
MAX_DIGITS=4933
MAX_OPS=20000000
RAW_CAP=16*1024**2

def need(ok,message):
 if not ok:raise ValueError(message)
def pin(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def finite_float(s):
 v=float(s);need(math.isfinite(v),'finite JSON float');return v
def integer(s):
 need(len(s.lstrip('-'))<=MAX_DIGITS,'integer lexical cap');return int(s)
def pairs(items):
 d={}
 for k,v in items:need(k not in d,'duplicate JSON key');d[k]=v
 return d
def unique(raw):
 return json.loads(raw,object_pairs_hook=pairs,parse_int=integer,parse_float=finite_float,
  parse_constant=lambda x:(_ for _ in ()).throw(ValueError('nonfinite JSON constant')))
def json_bytes(value,cap=RAW_CAP):
 out=io.BytesIO();encoder=json.JSONEncoder(sort_keys=True,separators=(',',':'),allow_nan=False)
 for piece in encoder.iterencode(value):
  b=piece.encode();need(out.tell()+len(b)+1<=cap,'encoded JSON cap');out.write(b)
 out.write(b'\n');return out.getvalue()
def expand(raw):
 d=zlib.decompressobj(16+zlib.MAX_WBITS);v=d.decompress(raw,RAW_CAP+1)
 need(len(v)<=RAW_CAP and d.eof and not d.unused_data and not d.unconsumed_tail,'one bounded gzip member')
 return v
def read(path,expected):
 p=Path(path);need(p.is_file() and not p.is_symlink(),'regular pinned input')
 b=p.read_bytes();need(pin(b)==expected,'input SHA and size: '+p.name);return b
def f64(raw,count):
 need(len(raw)==8*count,'F64 axes');v=struct.unpack('<'+str(count)+'d',raw)
 need(all(math.isfinite(x) for x in v),'finite F64 words');return v

class Arithmetic:
 def __init__(self,start_cpu,start_wall):
  self.operations=0;self.max_pre_bits=0;self.max_bits=0;self.start_cpu=start_cpu;self.start_wall=start_wall
 def tick(self):
  self.operations+=1;need(self.operations<=MAX_OPS,'exact operation cap')
  if self.operations%256==0:self.budget()
 def budget(self):
  need(time.process_time()-self.start_cpu<55,'CPU finalization reserve')
  need(time.monotonic()-self.start_wall<70,'wall finalization reserve')
 def check(self,x):
  bits=max(abs(x.numerator).bit_length(),x.denominator.bit_length())
  self.max_bits=max(bits,self.max_bits);need(bits<=MAX_BITS,'exact scalar cap');return x
 def pre(self,b):self.max_pre_bits=max(self.max_pre_bits,b);need(b<=PRE_BITS,'preoperation bit cap')
 def parse(self,s):
  self.tick();need(type(s) is str and re.fullmatch(r'-?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*)?',s) is not None,'canonical fraction lexical form')
  a,sep,b=s.partition('/');need(len(a.lstrip('-'))<=MAX_DIGITS and len(b)<=MAX_DIGITS,'fraction lexical cap')
  n=int(a);d=int(b) if sep else 1
  need(max(abs(n).bit_length(),d.bit_length())<=MAX_BITS,'fraction integer cap')
  x=self.check(F(n,d));need(str(x)==s,'canonical reduced Fraction');return x
 def word(self,v):
  self.tick();need(type(v) in (int,float) and math.isfinite(v),'finite numeric word')
  f=float(v);need(type(v) is not int or int(f)==v,'exact integer word conversion');return self.check(F(f))
 def add(self,a,b):
  self.tick();self.pre(max(abs(a.numerator).bit_length()+b.denominator.bit_length(),abs(b.numerator).bit_length()+a.denominator.bit_length())+1)
  self.pre(a.denominator.bit_length()+b.denominator.bit_length());return self.check(a+b)
 def mul(self,a,b):
  self.tick();self.pre(max(abs(a.numerator).bit_length()+abs(b.numerator).bit_length(),a.denominator.bit_length()+b.denominator.bit_length()));return self.check(a*b)
 def div(self,a,b):
  self.tick();need(b!=0,'nonzero divisor');self.pre(max(abs(a.numerator).bit_length()+b.denominator.bit_length(),a.denominator.bit_length()+abs(b.numerator).bit_length()));return self.check(a/b)
 def total(self,items):
  s=F(0)
  for x in items:s=self.add(s,x)
  return s

class Writer:
 def __init__(self,root):
  self.root=Path(root);self.root.mkdir(mode=0o700,exist_ok=False);self.size=0;self.manifest=[]
 def save(self,name,raw,terminal=False):
  need(not name.startswith('/') and '..' not in Path(name).parts,'safe relative output')
  need(len(raw)<=4*1024**2,'single output cap')
  limit=256*1024**2-(0 if terminal else 512*1024)
  need(self.size+len(raw)<=limit,'whole output cap/reserve')
  p=self.root/name;p.parent.mkdir(exist_ok=True,parents=True)
  with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
  self.size+=len(raw);record=dict(name=name,**pin(raw));self.manifest.append(record);return record
 def json(self,name,obj,terminal=False):
  raw=json_bytes(obj)
  return self.save(name,gzip.compress(raw,mtime=0) if name.endswith('.gz') else raw,terminal)
