"""Read-only raw-input/control-path count. No Gram/native/model execution."""
import hashlib,json,struct,time,os
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CORE_SHA="760c724db25024870c14f8724f858dd98fd29c8cee8408361fc123063b44214d"
INPUTS=(("configured_parent","db8a846f49cddef99a7b3db29d3cd439e8bd39cb8fbfa2cb053a2b74bade3c94"),("latest_retained","729fe4f859eec995514bf7f4c827576e29738bdd5c4de2b669d420e58dfd7332"))
def inspect(core_path,input_directory):
 started=time.process_time_ns();wall=time.perf_counter_ns()
 raw=core_path.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=CORE_SHA:raise ValueError("fixed original executed Core")
 core=json.loads(raw);functions={f["name"]:f for f in core["functions"]}
 counts={name:{b["id"]:len(b["ops"]) for b in f["blocks"]} for name,f in functions.items()}
 main=counts["pft_unit_f64_bytes_gram9"];bank=counts["unit53_add_bank4"];results=[]
 for parent,expected in INPUTS:
  data=(input_directory/(parent+".original_f64_first32x32.bin")).read_bytes()
  if len(data)!=8208 or hashlib.sha256(data).hexdigest()!=expected or struct.unpack_from("<QQ",data)!=(32,32):raise ValueError("original raw bytes")
  words=[w for (w,) in struct.iter_unpack("<Q",data[16:])]
  exponents=Counter();tails=Counter();shifts=[];nonzeros=[];negative=0
  admission_ops=0;normalization_ops=0;normalization_blocks=0
  removed=("col_odd_test","col_odd_step","col_odd_shift","col_normalized_bound","col_coupled_route","col_coupled_high")
  for word in words:
   e=(word>>52)&2047;f=word&((1<<52)-1);exponents[e]+=1
   admission_ops+=main["validate_test"]+main["validate_word"]+main["validate_zero_exp"]
   if e==0:
    if f:raise ValueError("domain")
    admission_ops+=main["validate_raw_zero"];shifts.append(0);nonzeros.append(False);continue
   if not 899<=e<=1022:raise ValueError("raw domain")
   admission_ops+=main["validate_range"]+main["validate_min_exp"]+main["validate_grid_route"]
   a=(1<<52)|f;u=0
   if e<951:
    d=951-e
    if a&((1<<d)-1):raise ValueError("grid")
    a>>=d;admission_ops+=main["validate_grid_bits"]
   else:u=e-951
   trailing=(a&-a).bit_length()-1;tails[trailing]+=1;u+=trailing
   shifts.append(u);nonzeros.append(True);negative+=word>>63
   normalization_ops+=(trailing+1)*main["col_odd_test"]+trailing*(main["col_odd_step"]+main["col_odd_shift"])+main["col_normalized_bound"]+main["col_coupled_route"]
   normalization_blocks+=3*trailing+3
   if u>71:normalization_ops+=main["col_coupled_high"];normalization_blocks+=1
  # Final scan condition after the last admitted input is also executed.
  admission_ops+=main["validate_test"]
  terms=0;bank_ops=0;routes=Counter();zero_shift_pairs=0
  for r in range(32):
   for j in range(32):
    for k in range(j,32):
     left=r*32+j;right=r*32+k
     if not (nonzeros[left] and nonzeros[right]):continue
     terms+=1;shift=shifts[left]+shifts[right];whole,bits=divmod(shift,64);routes[whole]+=1
     # Count selected source blocks only; do not multiply or sum source values.
     names=["entry","multiply","shift_gate","route","place_"+str(whole),"add","success"]
     if bits:names.append("shift_nonzero")
     else:zero_shift_pairs+=1
     for q in range(1,whole+1):names.append("route_"+str(q))
     bank_ops+=sum(bank[n] for n in names)
  pairs=32*32*33//2;outputs=32*33//2
  results.append({"parent":parent,"input_bytes":len(data),"input_sha256":expected,
   "shape":[32,32],"source_words":1024,"nonzero_words":sum(nonzeros),"negative_nonzero_words":negative,
   "biased_exponent_counts":{str(k):v for k,v in sorted(exponents.items())},
   "canonical_trailing_zero_counts":{str(k):v for k,v in sorted(tails.items())},
   "canonicalization_right_shift_steps":sum(k*v for k,v in tails.items()),
   "normalization_source_value_ops":normalization_ops,"normalization_source_block_visits":normalization_blocks,
   "raw_admission_source_value_ops_including_terminal_scan":admission_ops,
   "pair_iterations":pairs,"nonzero_bank_helper_calls":terms,"bank_helper_source_value_ops":bank_ops,
   "source_value_op_ratio_normalization_to_bank_only":normalization_ops/bank_ops,
   "bank_route_counts":{str(k):v for k,v in sorted(routes.items())},"product_shift_zero_remainder_pairs":zero_shift_pairs,
   "finalizer_calls":outputs,"u64_digit_multiplies":4*terms,
   "explicit_bank_helper_word_accesses":12*terms,"explicit_pair_main_word_accesses_when_all_nonzero":6*pairs,
   "left_column_cache_candidate_word_access_reduction_when_all_nonzero":5*(pairs-1024),
   "not_machine_instruction_counts":True,"not_component_timings":True})
 return {"schema":"pft.raw-F64-bank4-static-byte-cost-scope.v1","status":"EXISTING_RAW_BYTES_AND_SOURCE_BLOCK_COUNTS_ONLY",
  "source_core_sha256":CORE_SHA,"parents":results,"all_block_value_op_counts":counts,
  "candidate_normalization_removal_not_implemented_or_executed":True,
  "private_bank_helper_precondition_used_by_math":"mantissa<2^53; not mathematically dependent on odd parity",
  "cpu_ns":time.process_time_ns()-started,"wall_ns":time.perf_counter_ns()-wall,
  "new_native_calls":0,"new_Gram_evaluations":0,"new_model_calls":0,
  "scope":"Predict successful current source paths using existing exponent/trailing-zero fields; no matrix products, no Gram outputs, no target module calls."}
if __name__=="__main__":
 import argparse
 p=argparse.ArgumentParser();p.add_argument("--core",type=Path,required=True);p.add_argument("--inputs",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args()
 result=inspect(a.core,a.inputs)
 raw=(json.dumps(result,sort_keys=True,indent=2)+"\n").encode()
 with a.output.open("xb") as f:
  f.write(raw);f.flush();os.fsync(f.fileno())
 print(json.dumps({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"parents":result["parents"],"new_native":0,"new_Gram":0}))
