"""New raw-binary64 source-only HIA Core; copies the frozen bank helpers."""
import copy,hashlib,json,os,types
from pathlib import Path
HERE=Path(__file__).resolve().parent
BANK_SOURCE_SHA="cbae6c708d22a92c4454bed5ef94ed6c8bf38eed8853247392bab2ddf9301b71"
BANK_CORE_SHA="9f5d3aee4ccb3d6da879cb1c997b4c338f9664fde723b3c45bd82325c98a60aa"
def pinned(path,expected):
 raw=path.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("source identity")
 return raw
_bank_path=HERE/"make_unit53_bank4.py"
_BANK=types.ModuleType("_fixed_bank4_IR_author");_BANK.__file__=str(_bank_path)
exec(compile(pinned(_bank_path,BANK_SOURCE_SHA),str(_bank_path),"exec",dont_inherit=True),_BANK.__dict__)
B=_BANK.B
SYMBOL="pft_unit_f64_bytes_gram9"
MASK52=(1<<52)-1
MASK53=(1<<53)-1
MASK32=(1<<32)-1
MANTISSA=5610
ROW_QUOTIENT=5676
ROW_REMAINDER=5709
ROW_SIGN=5742
WORKSPACE_BYTES=46656
def document():
 bank=json.loads(pinned(HERE/"reference.bank4.core.json",BANK_CORE_SHA))
 helpers=copy.deepcopy([fn for fn in bank["functions"] if fn["name"]!="pft_unit_f64_gram9"])
 if [fn["name"] for fn in helpers]!=["unit53_add_bank4","unit9_finalize_bank4"]:raise ValueError("frozen private helpers")
 main=copy.deepcopy(next(fn for fn in bank["functions"] if fn["name"]=="pft_unit_f64_gram9"))
 main["name"]=SYMBOL
 original={b["id"]:copy.deepcopy(b) for b in main["blocks"]}
 prefix=[("x","readbuf"),("buf","mutbuf")]
 mk=[("m","usize"),("k","usize")]
 scanning=mk+[("q","usize")]
 col=mk+[("r","usize"),("j","usize")]
 new={}
 def block(name,extra=()):
  b=B(name,prefix+list(extra));new[name]=b;return b
 def vals(b,keys):return tuple(b.v[n] for n in keys)
 def common(b):return vals(b,("x","buf","m","k","q"))
 def column(b):return vals(b,("x","buf","m","k","r","j"))
 # Admission scans every IEEE-754 word before any workspace write.
 b=block("validate_word",scanning);x,buf,m,k,q=common(b)
 word=b.load(x,b.at(2,q));exp=b.mask(b.calc("shr",word,b.const(52,"u64"),"u64"),2047)
 fraction=b.mask(word,MASK52)
 b.branch(b.cmp("eq",exp,b.const(2047,"u64")),"bad_nonfinite",(),
          "validate_zero_exp",(*common(b),exp,fraction))
 scan_values=scanning+[("exp","u64"),("fraction","u64")]
 b=block("validate_zero_exp",scan_values);exp,fraction=b.v["exp"],b.v["fraction"]
 b.branch(b.cmp("eq",exp,b.const(0,"u64")),"validate_raw_zero",(*common(b),fraction),
          "validate_range",(*common(b),exp,fraction))
 b=block("validate_raw_zero",scanning+[("fraction","u64")])
 b.branch(b.cmp("eq",b.v["fraction"],b.const(0,"u64")),"validate_test",
          (*common(b)[:4],b.calc("add",b.v["q"],b.const(1))),"bad_subnormal")
 b=block("validate_range",scan_values)
 b.branch(b.cmp("le",b.v["exp"],b.const(1022,"u64")),"validate_min_exp",
          (*common(b),b.v["exp"],b.v["fraction"]),"bad_range")
 b=block("validate_min_exp",scan_values)
 b.branch(b.cmp("ge",b.v["exp"],b.const(899,"u64")),"validate_grid_route",
          (*common(b),b.v["exp"],b.v["fraction"]),"bad_grid_exp")
 b=block("validate_grid_route",scan_values)
 b.branch(b.cmp("ge",b.v["exp"],b.const(951,"u64")),"validate_test",
          (*common(b)[:4],b.calc("add",b.v["q"],b.const(1))),
          "validate_grid_bits",(*common(b),b.v["exp"],b.v["fraction"]))
 b=block("validate_grid_bits",scan_values)
 # Reached only for 899<=E<951, so all shifts are between 1 and 52.
 distance=b.calc("sub",b.const(951,"u64"),b.v["exp"],"u64")
 mask=b.calc("sub",b.calc("shl",b.const(1,"u64"),distance,"u64"),b.const(1,"u64"),"u64")
 significand=b.lor(b.v["fraction"],b.const(1<<52,"u64"))
 remainder=b.op("bit.and",[significand,mask],"u64")
 b.branch(b.cmp("eq",remainder,b.const(0,"u64")),"validate_test",
          (*common(b)[:4],b.calc("add",b.v["q"],b.const(1))),"bad_grid_fraction")
 # The row cache is populated only after the full immutable input was admitted.
 b=block("col_prepare",col);x,buf,m,k,r,j=column(b)
 index=b.calc("add",b.const(2),b.calc("add",b.calc("mul",r,k),j));word=b.load(x,index)
 absolute=b.mask(word,(1<<63)-1)
 b.branch(b.cmp("eq",absolute,b.const(0,"u64")),"col_store",
          (*column(b),b.const(0,"u64"),b.const(0,"u64"),b.const(0,"i64")),
          "col_normal",(*column(b),word))
 b=block("col_normal",col+[("word","u64")]);word=b.v["word"]
 exp=b.mask(b.calc("shr",word,b.const(52,"u64"),"u64"),2047)
 significand=b.lor(b.mask(word,MASK52),b.const(1<<52,"u64"))
 negative=b.cmp("ne",b.mask(word,1<<63),b.const(0,"u64"))
 sign=b.op("select",[negative,b.const(-1,"i64"),b.const(1,"i64")],"i64")
 b.branch(b.cmp("ge",exp,b.const(951,"u64")),"col_large_exp",
          (*column(b),exp,significand,sign),"col_small_exp",(*column(b),exp,significand,sign))
 normal=col+[("exp","u64"),("significand","u64"),("sgn","i64")]
 b=block("col_large_exp",normal)
 shift=b.calc("sub",b.v["exp"],b.const(951,"u64"),"u64")
 b.jump("col_odd_test",*column(b),b.v["significand"],shift,b.v["sgn"],b.const(0))
 b=block("col_small_exp",normal)
 distance=b.calc("sub",b.const(951,"u64"),b.v["exp"],"u64")
 value=b.calc("shr",b.v["significand"],distance,"u64")
 b.jump("col_odd_test",*column(b),value,b.const(0,"u64"),b.v["sgn"],b.const(0))
 normalized=col+[("odd","u64"),("shift","u64"),("sgn","i64")]
 normalize_loop=normalized+[("steps","usize")]
 def nvals(b):return (*column(b),b.v["odd"],b.v["shift"],b.v["sgn"])
 b=block("col_odd_test",normalize_loop)
 odd=b.mask(b.v["odd"],1)
 b.branch(b.cmp("eq",odd,b.const(1,"u64")),"col_normalized_bound",nvals(b),
          "col_odd_step",(*nvals(b),b.v["steps"]))
 b=block("col_odd_step",normalize_loop)
 b.branch(b.cmp("lt",b.v["steps"],b.const(52)),"col_odd_shift",
          (*nvals(b),b.v["steps"]),"internal_decode")
 b=block("col_odd_shift",normalize_loop)
 value=b.calc("shr",b.v["odd"],b.const(1,"u64"),"u64")
 shift=b.calc("add",b.v["shift"],b.const(1,"u64"),"u64")
 b.jump("col_odd_test",*column(b),value,shift,b.v["sgn"],b.calc("add",b.v["steps"],b.const(1)))
 b=block("col_normalized_bound",normalized)
 good=b.both(b.cmp("le",b.v["odd"],b.const(MASK53,"u64")),b.cmp("le",b.v["shift"],b.const(123,"u64")))
 b.branch(good,"col_coupled_route",nvals(b),"internal_decode")
 b=block("col_coupled_route",normalized)
 b.branch(b.cmp("le",b.v["shift"],b.const(71,"u64")),"col_store",nvals(b),
          "col_coupled_high",nvals(b))
 b=block("col_coupled_high",normalized)
 distance=b.calc("sub",b.const(124,"u64"),b.v["shift"],"u64")
 upper=b.calc("shl",b.const(1,"u64"),distance,"u64")
 b.branch(b.cmp("lt",b.v["odd"],upper),"col_store",nvals(b),"internal_decode")
 b=block("col_store",normalized);x,buf,m,k,r,j=column(b)
 odd,shift,sign=b.v["odd"],b.v["shift"],b.v["sgn"]
 lo=b.mask(odd,MASK32);hi=b.calc("shr",odd,b.const(32,"u64"),"u64")
 location=b.at(MANTISSA,j,2)
 b.store(buf,location,lo);b.store(buf,b.calc("add",location,b.const(1)),hi)
 quotient=b.calc("div",shift,b.const(64,"u64"),"u64")
 remainder=b.calc("sub",shift,b.calc("mul",quotient,b.const(64,"u64"),"u64"),"u64")
 b.store(buf,b.at(ROW_QUOTIENT,j),quotient);b.store(buf,b.at(ROW_REMAINDER,j),remainder)
 b.store(buf,b.at(ROW_SIGN,j),b.cast(sign,"u64","wrap"))
 b.jump("col_test",x,buf,m,k,r,b.calc("add",j,b.const(1)))
 statuses=[("bad_nonfinite",3),("bad_subnormal",4),("bad_range",5),
           ("bad_grid_exp",6),("bad_grid_fraction",7),("internal_decode",400)]
 for name,code in statuses:
  b=B(name,[]);b.ret(code);new[name]=b
 removed={"validate_zero","zero_encoding","validate_odd","validate_shift",
          "validate_coupled","validate_high_shift","bad_reserved","bad_zero",
          "bad_odd","bad_shift","bad_coupled"}
 if not removed<=set(original):raise AssertionError("packed source blocks")
 replaced=set(new)&set(original)
 if replaced!={"validate_word","col_prepare"}:raise AssertionError("fixed raw delta")
 main["blocks"]=[new[b["id"]].document() if b["id"] in replaced else b
                 for b in main["blocks"] if b["id"] not in removed]
 main["blocks"]+=[b.document() for name,b in new.items() if name not in original]
 after={b["id"]:b for b in main["blocks"]}
 for name,before in original.items():
  if name not in replaced|removed and after[name]!=before:raise AssertionError("unmodified bank block changed")
 return {"schema":"hepta.hia.program.v9","module":"pft_original_f64_bytes_bank4_v1",
         "functions":helpers+[main]}
if __name__=="__main__":
 data=document();raw=(json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode()
 output=HERE/"raw_f64_bank4.core.json"
 with output.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 print(json.dumps({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
  "sole_public_entry":SYMBOL,"workspace_bytes":WORKSPACE_BYTES,
  "private_helper_names":["unit53_add_bank4","unit9_finalize_bank4"],
  "functions":[{"name":fn["name"],"blocks":len(fn["blocks"]),
    "operations":sum(len(b["ops"]) for b in fn["blocks"])} for fn in data["functions"]],
  "HIA_verifier_calls":0,"HIA_compile_calls":0,"native_calls":0,"Gram_evaluations":0}))
