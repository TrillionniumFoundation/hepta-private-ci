"""Source-only q-dependent bank suffix candidate. No compiler/native/Gram calls."""
import copy,hashlib,json,os,types
from pathlib import Path
HERE=Path(__file__).resolve().parent
ORIGINAL_CORE_SHA="760c724db25024870c14f8724f858dd98fd29c8cee8408361fc123063b44214d"
BANK_AUTHOR_SHA="cbae6c708d22a92c4454bed5ef94ed6c8bf38eed8853247392bab2ddf9301b71"
MAG=561
def pinned(path,sha):
 raw=path.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("source pin")
 return raw
_author_path=HERE/"make_unit53_bank4.original.py"
_AUTHOR=types.ModuleType("_fixed_bank4_source_author")
_AUTHOR.__file__=str(_author_path)
exec(compile(pinned(_author_path,BANK_AUTHOR_SHA),str(_author_path),"exec",dont_inherit=True),_AUTHOR.__dict__)
B=_AUTHOR.B
def new_place(q):
 """Preserve original product-position domain checks before any bank mutation."""
 parameters=[("buf","mutbuf"),("whole","usize"),("bits","u64"),("t","usize"),("sgn","i64"),
             ("d0","u64"),("d1","u64"),("d2","u64")]
 b=B("place_"+str(q),parameters)
 zero=b.const(0,"u64");digits=[b.v["d"+str(i)] for i in range(3)]
 words=[zero]*4
 for i in range(3):
  if q+i<4:words[q+i]=digits[i]
 good=b.cmp("lt",words[3],b.const(1<<56,"u64"))
 for i in range(3):
  if q+i>=4:good=b.both(good,b.cmp("eq",digits[i],zero))
 active=digits[:min(3,4-q)]
 b.branch(good,"add_suffix_"+str(q),(b.v["buf"],b.v["t"],b.v["sgn"],*active),"bad_product_shift")
 return b.document()
def new_add(q):
 """No read/write below q; exact carry chain and unchanged final bound."""
 last=min(q+2,3)
 parameters=[("buf","mutbuf"),("t","usize"),("sgn","i64")]+[("z"+str(i),"u64") for i in range(q,last+1)]
 b=B("add_suffix_"+str(q),parameters)
 buf,t,sign=(b.v[k] for k in ("buf","t","sgn"))
 bank=b.op("select",[b.cmp("eq",sign,b.const(1,"i64")),b.const(0),b.const(4)],"usize")
 loc=b.calc("add",b.at(MAG,t,9),bank)
 carry=None;top=None
 for i in range(q,4):
  where=b.calc("add",loc,b.const(i))
  byte_offset=b.offset(where)
  a=b.op("buffer.load.u64.le",[buf,byte_offset],"u64")
  if i==q:
   # The lower zero increments prove incoming carry is zero.
   value=b.wrap("add",a,b.v["z"+str(i)])
   carry=b.bit(b.cmp("lt",value,a))
  elif i<=last:
   partial=b.wrap("add",a,b.v["z"+str(i)])
   c0=b.cmp("lt",partial,a)
   value=b.wrap("add",partial,carry)
   c1=b.cmp("lt",value,partial)
   carry=b.bit(b.either(c0,c1))
  else:
   # Only q=0 reaches this: the fourth product digit is zero.
   value=b.wrap("add",a,carry)
   carry=b.bit(b.cmp("lt",value,a))
  # One dominating checked byte offset is shared by the same load/store.
  # Store retains its normal borrowed-buffer bounds check.
  b.op("buffer.store.u64.le",[buf,byte_offset,value])
  top=value
 good=b.both(b.cmp("eq",carry,b.const(0,"u64")),b.cmp("lt",top,b.const(1<<61,"u64")))
 b.branch(good,"success",(),"bad_bank_bound")
 return b.document()
def document():
 raw=pinned(HERE/"raw_f64_bank4.original.core.json",ORIGINAL_CORE_SHA)
 original=json.loads(raw);doc=copy.deepcopy(original)
 if [f["name"] for f in doc["functions"]]!=["unit53_add_bank4","unit9_finalize_bank4","pft_unit_f64_bytes_gram9"]:
  raise ValueError("fixed functions")
 helper=doc["functions"][0];old={b["id"]:b for b in helper["blocks"]}
 if len(old)!=18 or "add" not in old:raise ValueError("fixed helper blocks")
 blocks=[]
 for block in helper["blocks"]:
  name=block["id"]
  if name.startswith("place_"):
   q=int(name.split("_")[1])
   if q not in range(4):raise ValueError("place domain")
   replacement=new_place(q)
   if replacement["params"]!=block["params"]:raise ValueError("place interface")
   blocks.append(replacement)
  elif name=="add":blocks.extend(new_add(q) for q in range(4))
  else:blocks.append(copy.deepcopy(block))
 helper["blocks"]=blocks
 doc["module"]="pft_original_f64_bytes_qskip_bank4_v1"
 if doc["functions"][1:]!=original["functions"][1:]:raise AssertionError("unmodified functions")
 for key in ("name","params","returns","effects","entry"):
  if helper[key]!=original["functions"][0][key]:raise AssertionError("helper interface")
 after={b["id"]:b for b in helper["blocks"]}
 for name,block in old.items():
  if name!="add" and not name.startswith("place_") and after[name]!=block:
   raise AssertionError("unmodified helper block")
 return doc
if __name__=="__main__":
 doc=document();raw=(json.dumps(doc,sort_keys=True,separators=(",",":"))+"\n").encode()
 path=HERE/"qskip_bank4.core.json"
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 print(json.dumps({"schema":"pft.qskip-bank4-source-generation.v1","bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
  "new_official_verifier_calls":0,"new_builds":0,"new_native_calls":0,"new_Gram_evaluations":0,
  "functions":[{"name":fn["name"],"blocks":len(fn["blocks"]),"value_ops":sum(len(b["ops"]) for b in fn["blocks"])} for fn in doc["functions"]]}))
