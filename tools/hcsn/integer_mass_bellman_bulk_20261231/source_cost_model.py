"""Source-only compositional VM tick bounds; never imports or executes Hepta."""
from pathlib import Path
import functools,hashlib,json,re
SOURCE=Path(__file__).parent.parent/"integer_mass_bellman_native_20261231/integer_mass_bellman.hepta"
EXPECTED="50ed655ca6abc5a821bc1ac5014cb98d654600b37f5d007f66d156e384e24390"
data=SOURCE.read_bytes();assert hashlib.sha256(data).hexdigest()==EXPECTED
functions={};fn=None;block=None
for number,line in enumerate(data.decode().splitlines(),1):
 if line.startswith("fn "):
  m=re.match(r"fn (\w+)\(([^)]*)\)",line);assert m
  fn={"name":m[1],"params":[p.split(":")[0] for p in m[2].split(",") if p],"blocks":{},"constants":{}}
  functions[m[1]]=fn
 elif line.startswith("block "):
  m=re.match(r"block (\w+)\(([^)]*)\)",line);assert m
  block={"lines":[],"successors":[],"name":m[1]}
  fn["blocks"][m[1]]=block
 elif line.startswith("  "):
  s=line.strip();block["lines"].append(s)
  if " = const() " in s:
   name=s.split(":",1)[0];fn["constants"][name]=json.loads(s.split("const() ",1)[1])["value"]
  if s.startswith("jump "):block["successors"]=[re.match(r"jump (\w+)\(",s)[1]]
  elif s.startswith("branch "):block["successors"]=re.findall(r"(\w+)\(",s)
primitive={"load32ro","load32rw","store32"}
def primitive_cost(name):
 f=functions[name];assert len(f["blocks"])==1
 b=next(iter(f["blocks"].values()));assert not b["successors"]
 return 1+len(b["lines"])
P={name:primitive_cost(name) for name in primitive}
class Bounds:
 def __init__(self,active_cap,proposal="original"):
  self.cap=active_cap;self.proposal=proposal;self.seen={}
 @functools.lru_cache(None)
 def cost(self,name,args=()):
  f=functions[name];values=dict(zip(f["params"],args));values.update(f["constants"])
  def n(index):
   x=args[index];assert type(x) is int and x>=0,(name,index,args)
   return x
  def local(label):
   count=len(f["blocks"][label]["lines"])
   for text in f["blocks"][label]["lines"]:
    m=re.search(r"call\(([^)]*)\) \{\"function\":\"(\w+)\"\}",text)
    if m:
     av=tuple(values.get(x) for x in m[1].split(",") if x)
     count+=self.cost(m[2],av)
   return count
  if name in primitive:return P[name]
  if name in {"im_zero","im_copy","im_copy_ro"}:
   size=n({"im_zero":2,"im_copy":3,"im_copy_ro":4}[name])
   if self.proposal!="original" and name=="im_zero":return 40
   if self.proposal!="original" and name=="im_copy":return 60
   return 1+local("entry")+(size+1)*local("loop")+size*local("item")+local("done")
  if name in {"im_length","im_length_ro"}:
   size=n(2)
   return 1+local("entry")+(size+1)*local("loop")+size*local("item")+local("empty")
  if name in {"im_compare","im_compare_ro"}:
   size=n(3)
   equal=1+local("entry")+(size+1)*local("loop")+size*local("item")+local("equal")
   if not size:return equal
   different=1+local("entry")+size*(local("loop")+local("item"))+local("different")+max(local("greater"),local("less"))
   return max(equal,different)
  if name in {"im_add","im_subtract"}:
   size=n(4)
   return 1+local("entry")+(size+1)*local("loop")+size*local("item")+local("done")
  if name=="im_child_mass":
   size=132
   return 1+local("entry")+max(local("first"),local("ordinary"))+(size+1)*local("loop")+size*local("item")+local("done")
  if name=="im_multiply":
   a,b=min(n(3),self.cap),min(n(5),self.cap)
   fixed_copy=(176+1)*local("copy")+176*local("copy_item")+local("done")
   if self.proposal=="bulk_and_reduction":fixed_copy=50*176+200
   return 1+local("entry")+(a+1)*local("outer")+a*local("row")+a*(b+1)*local("inner")+a*b*local("item")+a*local("row_end")+fixed_copy
  visiting=set()
  @functools.lru_cache(None)
  def path(label):
   if label in visiting:raise ValueError("unsummarized CFG cycle: "+name+":"+label)
   visiting.add(label)
   out=local(label)+max((path(x) for x in f["blocks"][label]["successors"]),default=0)
   visiting.remove(label);return out
  result=1+path("entry")
  self.seen.setdefault(name,[]).append(result)
  return result
