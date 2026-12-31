"""Frozen raw-F64/bank4 recipe; execute only in admitted prepare."""
import hashlib,json,math,os,struct,time,types
from pathlib import Path
REFERENCE_SHA="67532d369b6d51fe770e886433ab52d8230b93a442645c26d5b2cc00e0a47180"
_path=Path(__file__).with_name("fixed_unit9_cases.original.py");_raw=_path.read_bytes()
if hashlib.sha256(_raw).hexdigest()!=REFERENCE_SHA:raise ValueError("fixed synthetic mathematical source")
_OLD=types.ModuleType("_frozen_original_unit9_case_source");_OLD.__file__=str(_path)
exec(compile(_raw,str(_path),"exec",dont_inherit=True),_OLD.__dict__)
EXTENT=46656
CANONICAL_WORDS=5610
U64=(1<<64)-1
VALID_COUNT=26
REFUSAL_COUNT=46
NATIVE_QUALIFICATION_COUNT=72
ACTUAL_NATIVE_COUNT=10
TOTAL_NATIVE_COUNT=82
HOST_REFUSAL_COUNT=20
WARMUP_ORDER=("native_raw_f64_bank4","python_rowwise","python_columnsum")
MEASURED_ORDER=(
 ("native_raw_f64_bank4","python_rowwise","python_columnsum"),
 ("python_columnsum","python_rowwise","native_raw_f64_bank4"),
 ("native_raw_f64_bank4","python_columnsum","python_rowwise"),
 ("python_rowwise","python_columnsum","native_raw_f64_bank4"))
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def durable_bytes(path,raw):
 with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def packed(m,k,values):return struct.pack("<"+"Q"*(2+len(values)),m,k,*values)
def synthetic_from_exact_integers(rows):
 """Synthetic-only conversion; actual inputs are original-array byte slices."""
 m=len(rows);k=len(rows[0]);values=[]
 for row in rows:
  if len(row)!=k:raise ValueError("synthetic shape")
  for z in row:
   if type(z) is not int or not abs(z)<1<<124:raise ValueError("synthetic integer")
   if z:
    mag=abs(z);shift=(mag&-mag).bit_length()-1
    if (mag>>shift).bit_length()>53:raise ValueError("not exact binary64 source")
   value=math.ldexp(float(z),-124)
   numerator,denominator=value.as_integer_ratio()
   if numerator*(1<<124)!=z*denominator:raise ArithmeticError("synthetic F64 conversion not exact")
   values.append(value)
 return struct.pack("<QQ",m,k)+struct.pack("<"+str(m*k)+"d",*values)
def source_cases(bridge):
 cases=[]
 for name,rows,mode in _OLD.source_cases():
  raw=synthetic_from_exact_integers(rows)
  if bridge.oracle_rows_from_raw(raw)!=tuple(tuple(r) for r in rows):raise ArithmeticError("old mathematical case versus F64 bits")
  cases.append((name,raw,mode))
 # Signed zeros are admissible original F64 encodings, both producing integer 0.
 signed_zero_words=[0,1<<63,899<<52,(1<<63)|(899<<52)]
 cases.append(("original_f64_signed_zeros",packed(1,4,signed_zero_words),"ordinary"))
 seam=[]
 for exponent,fraction in ((899,0),(950,2),(951,1),(1022,(1<<52)-1)):
  word=(exponent<<52)|fraction;seam.extend((word,word|(1<<63)))
 cases.append(("original_f64_exponent_grid_seams",packed(2,4,seam),"ordinary"))
 if len(cases)!=VALID_COUNT or len({x[0] for x in cases})!=VALID_COUNT:raise ValueError("valid roster")
 return cases
def refusal_cases():
 cases=[]
 def add(name,raw,core=1,abi=0,input_length=None,output_length=EXTENT,mode="ordinary"):
  cases.append({"name":name,"kind":"external_refusal","input_hex":raw.hex(),"mode":mode,
   "input_length":len(raw) if input_length is None else input_length,"output_length":output_length,
   "expected_abi":abi,"expected_core":core,"oracle":None,"m":None,"k":None})
 minimal=packed(1,1,[899<<52])
 for label,m,k in (("m_zero",0,1),("m_high",33,1),("k_zero",1,0),("k_high",1,34),("m_u64",U64,1),("k_u64",1,U64)):
  add("dimension_"+label,packed(m,k,[]),core=2)
 for length in (0,8,15,16,23,25):add("input_length_"+str(length),minimal,input_length=length)
 for length in (0,8,EXTENT-8,EXTENT-1):add("output_length_"+str(length),minimal,output_length=length)
 add("abi_input_extent",minimal,abi=1,core=0,input_length=EXTENT+1)
 add("abi_output_extent",minimal,abi=1,core=0,output_length=EXTENT+1)
 add("abi_null_input",minimal,abi=2,core=0,mode="null_input")
 add("abi_null_output",minimal,abi=2,core=0,mode="null_output")
 add("abi_exact_alias",minimal,abi=4,core=0,mode="alias")
 add("abi_partial_overlap",minimal,abi=4,core=0,mode="partial_overlap")
 add("abi_input_address_wrap",minimal,abi=3,core=0,mode="input_address_wrap")
 add("abi_output_address_wrap",minimal,abi=3,core=0,mode="output_address_wrap")
 numeric=(("qnan",(2047<<52)|(1<<51),3),("snan",(2047<<52)|1,3),
          ("infinity",2047<<52,3),("unit",1023<<52,5),
          ("max_finite",(2046<<52)|((1<<52)-1),5),
          ("min_subnormal",1,4),("max_subnormal",(1<<52)-1,4),
          ("min_normal",1<<52,6),("below_grid",898<<52,6),
          ("odd_mantissa_exp950",(950<<52)|1,7))
 for label,word,core in numeric:
  for sign,signword in (("positive",0),("negative",1<<63)):
   add("raw_"+label+"_"+sign,packed(1,1,[word|signword]),core=core)
 for label,word,core in (("nan",(2047<<52)|(1<<51),3),("off_grid",(950<<52)|1,7)):
  values=[899<<52]*(32*33);values[-1]=word
  add("last_word_"+label,packed(32,33,values),core=core)
 if len(cases)!=REFUSAL_COUNT or len({x["name"] for x in cases})!=REFUSAL_COUNT:raise ValueError("refusal roster")
 return cases
def prepare(destination,bridge):
 started=time.monotonic();cpu=time.process_time();destination=Path(destination)
 cases=[];oracle_count=0;maximum_products=0
 for name,payload,mode in source_cases(bridge):
  m,k=bridge.raw_header(payload);rows=bridge.oracle_rows_from_raw(payload)
  # One original strong bigint Gram per synthetic source; never native.
  values=bridge.reference_gram_rowwise(rows);oracle_count+=1
  raw=_OLD.canonical(values,k);oracle_name=name+".canonical.private.bin"
  durable_bytes(destination/oracle_name,raw)
  cases.append({"name":name,"kind":"valid","mode":mode,"input_hex":payload.hex(),
   "input_length":len(payload),"output_length":EXTENT,"expected_abi":0,"expected_core":0,
   "m":m,"k":k,"oracle":{"path":oracle_name,**identity(raw)},
   "nonzero_pair_products":sum(row[j]!=0 and row[l]!=0 for row in rows for j in range(k) for l in range(j,k)),
   "maximum_u64_digit_multiplies":4*m*k*(k+1)//2})
  maximum_products+=4*m*k*(k+1)//2
 cases+=refusal_cases()
 fixture={"schema":"pft.hia-raw-f64-bank4-fixtures.v1","cases":cases,
  "valid_count":VALID_COUNT,"external_refusal_count":REFUSAL_COUNT,
  "native_qualification_count":NATIVE_QUALIFICATION_COUNT,"actual_native_count":ACTUAL_NATIVE_COUNT,
  "total_native_call_cap":TOTAL_NATIVE_COUNT,"host_refusal_count":HOST_REFUSAL_COUNT,
  "workspace_bytes":EXTENT,"canonical_words":CANONICAL_WORDS,"scratch_words":222,
  "address_wrap_case_covered":True,"partial_overlap_covered":True,
  "synthetic_direct_Gram_evaluations":oracle_count,"maximum_valid_u64_digit_multiplies":maximum_products,
  "original_signed_zero_bytes_accepted":True,"old_packed_ABI_reused":False}
 raw=(json.dumps(fixture,sort_keys=True,separators=(",",":"))+"\n").encode()
 if len(raw)>4<<20:raise ValueError("fixture FSIZE bound")
 durable_bytes(destination/"fixtures.private.json",raw)
 descriptor=os.open(destination,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(descriptor)
 finally:os.close(descriptor)
 return {"status":"RAW_F64_BANK4_FIXTURES_PREPARED_NOT_NATIVE","fixture":identity(raw),
  "valid_cases":VALID_COUNT,"external_refusals":REFUSAL_COUNT,
  "synthetic_direct_bigint_Gram_evaluations":oracle_count,"actual_Gram_evaluations":0,
  "native_invocations":0,"HIA_verifier_calls":0,"HIA_compile_calls":0,
  "preparation_cpu_seconds":time.process_time()-cpu,"preparation_wall_seconds":time.monotonic()-started}
if __name__=="__main__":raise SystemExit("Only generate inside the separately admitted supervised prepare phase.")
