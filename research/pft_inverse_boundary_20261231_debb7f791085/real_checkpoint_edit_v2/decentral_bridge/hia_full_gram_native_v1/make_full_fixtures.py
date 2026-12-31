"""Freeze bounded synthetic oracles; no HIA verifier/build/native call."""
import hashlib,json,os,random,resource,struct,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
BASE=1<<31
EXTENT=33680
CANONICAL_WORDS=3927
SIGN_WORDS=561
LIMBS=6
MAX_N=(1<<52)-1
MAX_Z=(1<<62)-1
REFERENCE={"bytes":111267,"sha256":"7850c3846593ea1512b0412c5e928be88abe64a156dbab521df105a2fd276e3b"}

def identity(raw):
 return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def pack_input(weights,rows,m=None,k=None):
 actual_m=len(weights);actual_k=len(rows[0]) if rows else 0
 words=[actual_m if m is None else m,actual_k if k is None else k]
 words+=weights+[z&((1<<64)-1) for row in rows for z in row]
 return struct.pack("<"+"Q"*len(words),*words)

def oracle_words(weights,rows):
 m=len(weights);k=len(rows[0])
 words=[0]*CANONICAL_WORDS
 t=0
 for j in range(k):
  for ell in range(j,k):
   value=sum(weights[r]*rows[r][j]*rows[r][ell] for r in range(m))
   sign=(value>0)-(value<0);magnitude=abs(value)
   words[t]=sign&((1<<64)-1)
   for q in range(LIMBS):
    words[SIGN_WORDS+6*t+q]=magnitude&(BASE-1);magnitude>>=31
   if magnitude:raise ValueError("Synthetic oracle exceeded six limbs")
   t+=1
 return struct.pack("<"+"Q"*len(words),*words)

def valid_case(name,weights,rows,mode="ordinary"):
 m=len(weights);k=len(rows[0])
 assert 1<=m<=32 and 1<=k<=33 and len(rows)==m and all(len(row)==k for row in rows)
 assert all(type(n) is int and 0<=n<1<<52 for n in weights)
 assert all(type(z) is int and -(1<<62)<z<1<<62 for row in rows for z in row)
 raw=pack_input(weights,rows)
 pairs=k*(k+1)//2
 return {"name":name,"kind":"valid","mode":mode,"input_hex":raw.hex(),
         "input_length":len(raw),"output_length":EXTENT,"m":m,"k":k,
         "expected_abi":0,"expected_core":0,"expected_canonical_hex":oracle_words(weights,rows).hex(),
         "static_digit_multiplications":m*(4*k+8*pairs),
         "static_row_end_carries":m*(2*k+4*pairs)}

def rejected_case(name,raw,input_length=None,output_length=EXTENT,abi=0,core=1,mode="ordinary"):
 return {"name":name,"kind":"external_refusal","mode":mode,"input_hex":raw.hex(),
         "input_length":len(raw) if input_length is None else input_length,
         "output_length":output_length,"expected_abi":abi,"expected_core":core,
         "expected_canonical_hex":None,"static_digit_multiplications":0,"static_row_end_carries":0}

def generate():
 cases=[]
 cases.append(valid_case("minimal_1x1",[1],[[1]]))
 cases.append(valid_case("max_domain_32x33",[MAX_N]*32,
                          [[MAX_Z if (j+r)%2==0 else -MAX_Z for j in range(33)] for r in range(32)]))
 cases.append(valid_case("zero_weights_32x33",[0]*32,
                          [[MAX_Z if j%2==0 else -MAX_Z for j in range(33)] for _ in range(32)]))
 cases.append(valid_case("zero_sources_32x33",[MAX_N]*32,[[0]*33 for _ in range(32)]))
 cases.append(valid_case("negative_cross",[3],[[7,-11]]))
 cases.append(valid_case("exact_cross_cancellation",[1<<50,1<<50],[[1<<61,1<<60],[1<<61,-(1<<60)]]))
 cases.append(valid_case("borrow_keep_positive",[1<<50,1],[[1<<61,1<<60],[-1,1]]))
 cases.append(valid_case("borrow_flip_negative",[1,1<<50],[[1,1],[-(1<<61),1<<60]]))
 cases.append(valid_case("zero_term_preserves_accumulator",[1,1,0],[[2,3],[0,5],[MAX_Z,-MAX_Z]]))
 cases.append(valid_case("cancel_then_negative",[1,1,1],[[BASE,1],[-BASE,1],[-1,1]]))
 cases.append(valid_case("wide_single_row_1x33",[MAX_N],[[0 if j%5==0 else (-1 if j%2 else 1)*(MAX_Z-j) for j in range(33)]]))
 cases.append(valid_case("tall_single_column_32x1",[j*j for j in range(32)],[[(-1 if j%2 else 1)*(j+1)] for j in range(32)]))
 random_shapes=((1,2),(2,3),(7,16),(16,17),(28,33),(32,32))
 for index,(m,k) in enumerate(random_shapes):
  rng=random.Random(2026123100+index)
  weights=[rng.randrange(1<<52) for _ in range(m)]
  rows=[[rng.randrange(-(1<<62)+1,1<<62) for _ in range(k)] for _ in range(m)]
  cases.append(valid_case("seeded_random_%d_%dx%d"%(index,m,k),weights,rows))
 cases.append(valid_case("unaligned_input",[2,3,5],[[1,-2,3],[4,0,-6],[-7,8,9]],"unaligned_input"))
 cases.append(valid_case("unaligned_output",[1,2,3,4,5],[[(-1 if (r+j)%2 else 1)*(1+r*7+j) for j in range(7)] for r in range(5)],"unaligned_output"))

 minimal=pack_input([1],[[1]])
 for label,m,k in (("m_zero",0,1),("m_high",33,1),("k_zero",1,0),
                   ("k_high",1,34),("m_u64_max",(1<<64)-1,1),("k_u64_max",1,(1<<64)-1)):
  cases.append(rejected_case("invalid_dimension_"+label,struct.pack("<QQ",m,k),core=2))
 for label,n in (("boundary",1<<52),("u64_max",(1<<64)-1)):
  cases.append(rejected_case("invalid_weight_"+label,pack_input([n],[[1]]),core=3))
 for label,z in (("positive_boundary",1<<62),("negative_boundary",-(1<<62)),
                 ("i64_max",(1<<63)-1),("i64_min",-(1<<63))):
  cases.append(rejected_case("invalid_source_"+label,pack_input([1],[[z]]),core=4))
 for length in (0,8,15,16,31,33):
  cases.append(rejected_case("invalid_input_length_"+str(length),minimal,input_length=length))
 for length in (0,8,EXTENT-8,EXTENT-1):
  cases.append(rejected_case("invalid_output_length_"+str(length),minimal,output_length=length))
 cases.append(rejected_case("abi_input_extent",minimal,input_length=EXTENT+1,abi=1,core=0))
 cases.append(rejected_case("abi_null_input",minimal,abi=2,core=0,mode="null_input"))
 cases.append(rejected_case("abi_null_output",minimal,abi=2,core=0,mode="null_output"))
 cases.append(rejected_case("abi_exact_alias",minimal,abi=4,core=0,mode="alias"))
 weights=[1]*32;weights[-1]=1<<52
 cases.append(rejected_case("late_invalid_weight",pack_input(weights,[[1]*33 for _ in range(32)]),core=3))
 rows=[[1]*33 for _ in range(32)];rows[-1][-1]=1<<62
 cases.append(rejected_case("late_invalid_source",pack_input([1]*32,rows),core=4))
 assert len(cases)==48 and len({x["name"] for x in cases})==48
 assert sum(x["kind"]=="valid" for x in cases)==20
 assert sum(x["kind"]=="external_refusal" for x in cases)==28
 return cases

def prepare(destination):
 started=time.monotonic();cpu=time.process_time()
 destination=Path(destination)
 reference_raw=(ROOT/"reference_payload.private.json").read_bytes()
 assert identity(reference_raw)==REFERENCE
 cases=generate()
 document={"schema":"pft.hia-full-gram-synthetic-fixtures.v1","cases":cases,
  "valid_count":20,"external_refusal_count":28,"synthetic_count":48,
  "real_reference_identity":REFERENCE,
  "real_case_order":[{"parent":parent,"rows":rows,"zero_padding_rows":rows-28}
                    for parent in ("configured_parent","latest_retained") for rows in (28,32)],
  "workspace_bytes":EXTENT,"canonical_words":CANONICAL_WORDS,
  "scratch_words_excluded_from_value_comparison":283,
  "allocation_body_bytes":EXTENT+16,"guards_bytes_each_side":16,
  "oracle_scope":"Synthetic Python exact integers only; real expected values reused from the previously frozen lifted payload.",
  "static_synthetic_digit_multiplications":sum(x["static_digit_multiplications"] for x in cases),
  "static_synthetic_row_end_carries":sum(x["static_row_end_carries"] for x in cases)}
 raw=(json.dumps(document,sort_keys=True,separators=(",",":"))+"\n").encode()
 assert len(raw)<=4*1024**2
 with (destination/"full_fixtures.private.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
 directory=os.open(destination,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:os.fsync(directory)
 finally:os.close(directory)
 return {"status":"HIA_FULL_GRAM_FIXTURES_PREPARED_NOT_NATIVE",
   "fixture":identity(raw),"generator":identity(Path(__file__).read_bytes()),"reference":REFERENCE,
   "synthetic_oracles_generated":20,"external_refusals_prepared":28,
   "actual_reference_Gram_recomputed":0,"HIA_verifier_calls":0,"HIA_compile_calls":0,
   "native_invocations":0,"actual_scientific_records_executed":0,
   "preparation_cpu_seconds":time.process_time()-cpu,"preparation_wall_seconds":time.monotonic()-started,
   "static_synthetic_digit_multiplications":document["static_synthetic_digit_multiplications"],
   "static_synthetic_row_end_carries":document["static_synthetic_row_end_carries"]}

if __name__=="__main__":
 raise SystemExit("Use the separately frozen supervised prepare phase after review.")
