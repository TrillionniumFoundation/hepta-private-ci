"""Source-only two-bank, four-u64 candidate; no HIA/Gram/native execution."""
import copy,hashlib,json,os,types
from pathlib import Path
HERE=Path(__file__).resolve().parent
AUTHOR_SHA="9240af0f1287cbb8fc4fa6732be3ff67c79a8e99f94123b100f24e0a8518ffc1"
CORE_SHA="2e8d026d9c01e6b6f9a2328ff1d5bd4a1960623b4fbc5498bab310cc4b4ef089"
def pinned(path,sha):
 raw=path.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("fixed source identity")
 return raw
_author_raw=pinned(HERE/"core_author_reference.py",AUTHOR_SHA)
_AUTHOR=types.ModuleType("_fixed_source_only_IR_author")
_AUTHOR.__file__=str(HERE/"core_author_reference.py")
exec(compile(_author_raw,_AUTHOR.__file__,"exec",dont_inherit=True),_AUTHOR.__dict__)
SLOTS=561
MAG=561
MANTISSA=5610
ROW_QUOTIENT=5676
ROW_REMAINDER=5709
ROW_SIGN=5742
WORDS=5832
WORKSPACE_BYTES=46656
U64=(1<<64)-1
MASK31=(1<<31)-1
MASK32=(1<<32)-1
class B(_AUTHOR.Block):
 def const(self,value,typ="usize"):
  key=(typ,type(value),value)
  cache=getattr(self,"_literals",None)
  if cache is None:self._literals={};cache=self._literals
  if key not in cache:cache[key]=super().const(value,typ)
  return cache[key]
 def cast(self,value,typ,mode="checked"):return self.op("int.cast",[value],typ,{"mode":mode})
 def call(self,name,args):return self.op("call",args,"u32",{"function":name})
 def retvalue(self,value):self.term={"op":"ret","values":[value]}
 def at(self,base,variable,stride=1):
  offset=variable if stride==1 else self.calc("mul",variable,self.const(stride))
  return self.calc("add",self.const(base),offset)
 def wrap(self,op,a,b):return self.op("int."+op+".wrap",[a,b],"u64")
 def mask(self,a,value):return self.op("bit.and",[a,self.const(value,"u64")],"u64")
 def lor(self,a,b):return self.op("bit.or",[a,b],"u64")
 def both(self,a,b):return self.op("bool.and",[a,b],"bool")
 def either(self,a,b):return self.op("bool.or",[a,b],"bool")
 def bit(self,condition):return self.op("select",[condition,self.const(1,"u64"),self.const(0,"u64")],"u64")
class Flow:
 def __init__(self,name,base):self.name,self.base,self.blocks=name,list(base),[]
 def block(self,name,extra=(),base=True):
  b=B(name,(self.base if base else [])+list(extra));self.blocks.append(b);return b
 def finish(self):
  return {"name":self.name,"params":self.blocks[0].params,"returns":["u32"],
   "effects":["read","write","trap"],"entry":"entry","blocks":[b.document() for b in self.blocks]}
 def statuses(self,items):
  for name,value in items:self.block(name,base=False).ret(value)

def add_bank4():
 """Main-only helper: exact 32+21 multiplication, SSA shift, unsigned bank."""
 base=[("buf","mutbuf"),("left","usize"),("right","usize"),("whole","usize"),
       ("bits","u64"),("t","usize"),("sgn","i64")]
 keys=tuple(k for k,_ in base)
 shared=[(k,t) for k,t in base if k not in ("left","right")]
 f=Flow("unit53_add_bank4",shared)
 def values(b):return tuple(b.v[k] for k in keys)
 def state(b):return tuple(b.v[k] for k,_ in shared)
 b=f.block("entry",base,base=False);buf,left,right,whole,bits,t,sgn=values(b)
 good=b.both(b.cmp("le",whole,b.const(3)),b.cmp("le",bits,b.const(63,"u64")))
 good=b.both(good,b.cmp("lt",t,b.const(SLOTS)))
 good=b.both(good,b.either(b.cmp("eq",sgn,b.const(1,"i64")),b.cmp("eq",sgn,b.const(-1,"i64"))))
 b.branch(good,"multiply",values(b),"bad_precondition")
 b=f.block("multiply",base,base=False);buf,left,right,whole,bits,t,sgn=values(b)
 a0=b.load(buf,left);a1=b.load(buf,b.calc("add",left,b.const(1)))
 z0=b.load(buf,right);z1=b.load(buf,b.calc("add",right,b.const(1)))
 # Main supplies a0,z0<2^32 and a1,z1<2^21.
 p00=b.calc("mul",a0,z0,"u64")
 cross=b.calc("add",b.calc("mul",a0,z1,"u64"),b.calc("mul",a1,z0,"u64"),"u64")
 p11=b.calc("mul",a1,z1,"u64")
 shifted=b.calc("shl",b.mask(cross,MASK32),b.const(32,"u64"),"u64")
 lo=b.wrap("add",p00,shifted);carry=b.bit(b.cmp("lt",lo,p00))
 hi=b.calc("add",b.calc("add",p11,b.calc("shr",cross,b.const(32,"u64"),"u64"),"u64"),carry,"u64")
 b.branch(b.cmp("lt",hi,b.const(1<<42,"u64")),"shift_gate",(*state(b),lo,hi),"bad_product")
 extras=[("lo","u64"),("hi","u64")]
 b=f.block("shift_gate",extras);lo,hi=b.v["lo"],b.v["hi"]
 b.branch(b.cmp("eq",b.v["bits"],b.const(0,"u64")),"route",(*state(b),lo,hi,b.const(0,"u64")),
          "shift_nonzero",(*state(b),lo,hi))
 b=f.block("shift_nonzero",extras);bits=b.v["bits"];lo,hi=b.v["lo"],b.v["hi"]
 distance=b.calc("sub",b.const(64,"u64"),bits,"u64") # 1..63
 mask=b.calc("sub",b.calc("shl",b.const(1,"u64"),distance,"u64"),b.const(1,"u64"),"u64")
 d0=b.calc("shl",b.op("bit.and",[lo,mask],"u64"),bits,"u64")
 d1=b.lor(b.calc("shr",lo,distance,"u64"),b.calc("shl",b.op("bit.and",[hi,mask],"u64"),bits,"u64"))
 d2=b.calc("shr",hi,distance,"u64")
 b.jump("route",*state(b),d0,d1,d2)
 digits=[("d0","u64"),("d1","u64"),("d2","u64")]
 for q in range(3):
  name="route" if q==0 else "route_"+str(q)
  b=f.block(name,digits);args=(*state(b),b.v["d0"],b.v["d1"],b.v["d2"])
  b.branch(b.cmp("eq",b.v["whole"],b.const(q)),"place_"+str(q),args,"route_"+str(q+1),args)
 b=f.block("route_3",digits);b.jump("place_3",*state(b),b.v["d0"],b.v["d1"],b.v["d2"])
 for q in range(4):
  b=f.block("place_"+str(q),digits);zero=b.const(0,"u64");d=[b.v["d0"],b.v["d1"],b.v["d2"]]
  words=[zero]*4
  for j in range(3):
   if q+j<4:words[q+j]=d[j]
  valid=b.cmp("lt",words[3],b.const(1<<56,"u64"))
  for j in range(3):
   if q+j>=4:valid=b.both(valid,b.cmp("eq",d[j],zero))
  # A nonzero component outside four words is always refused.
  b.branch(valid,"add",(b.v["buf"],b.v["t"],b.v["sgn"],*words),"bad_product_shift")
 term=[("z"+str(i),"u64") for i in range(4)]
 b=f.block("add",[("buf","mutbuf"),("t","usize"),("sgn","i64")]+term,base=False);buf,t,sgn=(b.v[k] for k in ("buf","t","sgn"))
 bank=b.op("select",[b.cmp("eq",sgn,b.const(1,"i64")),b.const(0),b.const(4)],"usize")
 loc=b.calc("add",b.at(MAG,t,9),bank);carry=b.const(0,"u64");results=[]
 for q in range(4):
  where=b.calc("add",loc,b.const(q));a=b.load(buf,where);z=b.v["z"+str(q)]
  partial=b.wrap("add",a,z);c0=b.cmp("lt",partial,a)
  value=b.wrap("add",partial,carry);c1=b.cmp("lt",value,partial)
  carry=b.bit(b.either(c0,c1));results.append(value);b.store(buf,where,value)
 ok=b.both(b.cmp("eq",carry,b.const(0,"u64")),b.cmp("lt",results[3],b.const(1<<61,"u64")))
 b.branch(ok,"success",(),"bad_bank_bound")
 f.statuses([("success",0),("bad_precondition",1),("bad_product",2),
             ("bad_product_shift",3),("bad_bank_bound",4)])
 return f.finish()

def finalize_bank4():
 """Main-only helper: P-N once per output, then original signed radix31 wire."""
 f=Flow("unit9_finalize_bank4",[("buf","mutbuf"),("t","usize")])
 b=f.block("entry");buf,t=b.v["buf"],b.v["t"]
 b.branch(b.cmp("lt",t,b.const(SLOTS)),"load",(buf,t),"bad_slot")
 b=f.block("load");buf,t=b.v["buf"],b.v["t"];loc=b.at(MAG,t,9)
 positives=[b.load(buf,b.calc("add",loc,b.const(q))) for q in range(4)]
 negatives=[b.load(buf,b.calc("add",loc,b.const(4+q))) for q in range(4)]
 ok=b.both(b.cmp("lt",positives[3],b.const(1<<61,"u64")),b.cmp("lt",negatives[3],b.const(1<<61,"u64")))
 b.branch(ok,"compare_3",(buf,t,*positives,*negatives),"bad_bank")
 extra=[("p"+str(i),"u64") for i in range(4)]+[("n"+str(i),"u64") for i in range(4)]
 def arrays(b):return ([b.v["p"+str(i)] for i in range(4)],[b.v["n"+str(i)] for i in range(4)])
 for q in range(3,-1,-1):
  b=f.block("compare_"+str(q),extra);buf,t=b.v["buf"],b.v["t"];pp,nn=arrays(b)
  same="compare_"+str(q-1) if q else "zero"
  same_args=(buf,t,*pp,*nn) if q else (buf,t)
  b.branch(b.cmp("eq",pp[q],nn[q]),same,same_args,"subtract",(buf,t,*pp,*nn,b.cmp("gt",pp[q],nn[q])))
 b=f.block("zero");buf,t=b.v["buf"],b.v["t"];loc=b.at(MAG,t,9)
 for q in range(9):b.store(buf,b.calc("add",loc,b.const(q)),b.const(0,"u64"))
 b.store(buf,t,b.const(0,"u64"));b.ret(0)
 b=f.block("subtract",extra+[("positive","bool")]);buf,t=b.v["buf"],b.v["t"];pp,nn=arrays(b)
 positive=b.v["positive"];sgn=b.op("select",[positive,b.const(1,"i64"),b.const(-1,"i64")],"i64")
 borrow=b.const(0,"u64");magnitude=[]
 for q in range(4):
  a=b.op("select",[positive,pp[q],nn[q]],"u64")
  z=b.op("select",[positive,nn[q],pp[q]],"u64")
  partial=b.wrap("sub",a,z);b0=b.cmp("lt",a,z)
  value=b.wrap("sub",partial,borrow);b1=b.cmp("lt",partial,borrow)
  borrow=b.bit(b.either(b0,b1));magnitude.append(value)
 good=b.both(b.cmp("eq",borrow,b.const(0,"u64")),b.cmp("lt",magnitude[3],b.const(1<<61,"u64")))
 b.branch(good,"pack",(buf,t,sgn,*magnitude),"bad_subtract")
 b=f.block("pack",[("sgn","i64")]+[("w"+str(q),"u64") for q in range(4)])
 buf,t,sgn=b.v["buf"],b.v["t"],b.v["sgn"];w=[b.v["w"+str(q)] for q in range(4)]
 def shr(value,n):return b.calc("shr",value,b.const(n,"u64"),"u64")
 def shl(value,n):return b.calc("shl",value,b.const(n,"u64"),"u64")
 digits=[b.mask(w[0],MASK31),b.mask(shr(w[0],31),MASK31),
         b.lor(shr(w[0],62),shl(b.mask(w[1],(1<<29)-1),2)),
         b.mask(shr(w[1],29),MASK31),
         b.lor(shr(w[1],60),shl(b.mask(w[2],(1<<27)-1),4)),
         b.mask(shr(w[2],27),MASK31),
         b.lor(shr(w[2],58),shl(b.mask(w[3],(1<<25)-1),6)),
         b.mask(shr(w[3],25),MASK31),shr(w[3],56)]
 # All eight bank words were loaded into SSA before any in-place wire stores.
 loc=b.at(MAG,t,9)
 for q,digit in enumerate(digits):b.store(buf,b.calc("add",loc,b.const(q)),digit)
 b.store(buf,t,b.cast(sgn,"u64","wrap"));b.ret(0)
 f.statuses([("bad_slot",1),("bad_bank",2),("bad_subtract",3)])
 return f.finish()

def main_function():
 reference=json.loads(pinned(HERE/"reference.cse.core.json",CORE_SHA))
 main=copy.deepcopy(next(fn for fn in reference["functions"] if fn["name"]=="pft_unit_f64_gram9"))
 original={b["id"]:copy.deepcopy(b) for b in main["blocks"]}
 mk=[("m","usize"),("k","usize")];row=mk+[("r","usize")]
 col=row+[("j","usize")];pair=col+[("ell","usize"),("t","usize")]
 prefix=[("x","readbuf"),("buf","mutbuf")]
 new={}
 def block(name,extra=()):
  b=B(name,prefix+list(extra));new[name]=b;return b
 b=block("row_test",row);x,buf,m,k,r=(b.v[n] for n in ("x","buf","m","k","r"))
 b.branch(b.cmp("lt",r,m),"col_test",(x,buf,m,k,r,b.const(0)),"finalize_start",(x,buf,m,k))
 b=block("col_prepare",col);x,buf,m,k,r,j=(b.v[n] for n in ("x","buf","m","k","r","j"))
 index=b.calc("add",b.const(2),b.calc("add",b.calc("mul",r,k),j))
 word=b.load(x,index);odd=b.mask(word,(1<<53)-1)
 shift=b.mask(b.calc("shr",word,b.const(53,"u64"),"u64"),127)
 negative=b.cmp("ne",b.mask(word,1<<60),b.const(0,"u64"))
 nonzero=b.op("select",[negative,b.const(-1,"i64"),b.const(1,"i64")],"i64")
 sign=b.op("select",[b.cmp("eq",odd,b.const(0,"u64")),b.const(0,"i64"),nonzero],"i64")
 lo=b.mask(odd,MASK32);hi=b.calc("shr",odd,b.const(32,"u64"),"u64")
 loc=b.at(MANTISSA,j,2);b.store(buf,loc,lo);b.store(buf,b.calc("add",loc,b.const(1)),hi)
 quotient=b.calc("div",shift,b.const(64,"u64"),"u64")
 remainder=b.calc("sub",shift,b.calc("mul",quotient,b.const(64,"u64"),"u64"),"u64")
 b.store(buf,b.at(ROW_QUOTIENT,j),quotient);b.store(buf,b.at(ROW_REMAINDER,j),remainder)
 b.store(buf,b.at(ROW_SIGN,j),b.cast(sign,"u64","wrap"))
 b.jump("col_test",x,buf,m,k,r,b.calc("add",j,b.const(1)))
 b=block("pair_shift",pair+[("sgn","i64")])
 x,buf,m,k,r,j,ell,t,sgn=(b.v[n] for n in ("x","buf","m","k","r","j","ell","t","sgn"))
 qj=b.load(buf,b.at(ROW_QUOTIENT,j));ql=b.load(buf,b.at(ROW_QUOTIENT,ell))
 rj=b.load(buf,b.at(ROW_REMAINDER,j));rl=b.load(buf,b.at(ROW_REMAINDER,ell))
 rem=b.calc("add",rj,rl,"u64")
 carry=b.bit(b.cmp("ge",rem,b.const(64,"u64")))
 whole=b.cast(b.calc("add",b.calc("add",qj,ql,"u64"),carry,"u64"),"usize")
 bits=b.calc("sub",rem,b.calc("mul",carry,b.const(64,"u64"),"u64"),"u64")
 status=b.call("unit53_add_bank4",[buf,b.at(MANTISSA,j,2),b.at(MANTISSA,ell,2),whole,bits,t,sgn])
 b.branch(b.cmp("eq",status,b.const(0,"u32")),"pair_next",(x,buf,m,k,r,j,ell,t),"internal_product",(status,))
 b=block("finalize_start",mk);x,buf,m,k=(b.v[n] for n in ("x","buf","m","k"))
 n=b.calc("div",b.calc("mul",k,b.calc("add",k,b.const(1))),b.const(2))
 b.jump("finalize_test",x,buf,n,b.const(0))
 loop=[("n","usize"),("t","usize")]
 b=block("finalize_test",loop);x,buf,n,t=(b.v[q] for q in ("x","buf","n","t"))
 b.branch(b.cmp("lt",t,n),"finalize_call",(x,buf,n,t),"success")
 b=block("finalize_call",loop);x,buf,n,t=(b.v[q] for q in ("x","buf","n","t"))
 status=b.call("unit9_finalize_bank4",[buf,t])
 b.branch(b.cmp("eq",status,b.const(0,"u32")),"finalize_next",(x,buf,n,t),"internal_finalize",(status,))
 b=block("finalize_next",loop);x,buf,n,t=(b.v[q] for q in ("x","buf","n","t"))
 b.jump("finalize_test",x,buf,n,b.calc("add",t,b.const(1)))
 error=B("internal_finalize",[("status","u32")])
 error.retvalue(error.calc("add",error.v["status"],error.const(300,"u32"),"u32"))
 removed={"pair_accumulate","internal_accumulate"}
 replaced=set(new)&set(original)
 if replaced!={"row_test","col_prepare","pair_shift"}:raise AssertionError("source delta")
 main["blocks"]=[new[b["id"]].document() if b["id"] in new else b for b in main["blocks"] if b["id"] not in removed]
 main["blocks"] += [b.document() for name,b in new.items() if name not in original]+[error.document()]
 after={b["id"]:b for b in main["blocks"]}
 for name,before in original.items():
  if name not in replaced|removed and after[name]!=before:raise AssertionError("untouched source block changed")
 return main

def document():
 return {"schema":"hepta.hia.program.v9","module":"pft_unit53_two_bank4_source_v1",
         "functions":[add_bank4(),finalize_bank4(),main_function()]}

if __name__=="__main__":
 output=HERE/"unit53_bank4.core.json"
 raw=(json.dumps(document(),sort_keys=True,separators=(",",":"))+"\n").encode()
 with output.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 print(json.dumps({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
  "HIA_verifier_calls":0,"HIA_compile_calls":0,"native_calls":0,"Gram_evaluations":0}))
