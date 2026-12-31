"""Fixed unit-F64-dyadic case recipe. Generate only in admitted prepare phase."""
import hashlib
import json
import os
from pathlib import Path
import random
import struct
import time

EXTENT=46656
CANONICAL_WORDS=5610
SLOTS=561
BASE=1<<31
MASK=(1<<53)-1
MAX_Z=MASK<<71
U64=(1<<64)-1
WARMUP_ORDER=("native_unit9","python_rowwise","python_columnsum")
MEASURED_ORDER=(
    ("native_unit9","python_rowwise","python_columnsum"),
    ("python_columnsum","python_rowwise","native_unit9"),
    ("native_unit9","python_columnsum","python_rowwise"),
    ("python_rowwise","python_columnsum","native_unit9"))
VALID_COUNT=24
REFUSAL_COUNT=42
NATIVE_QUALIFICATION_COUNT=VALID_COUNT+REFUSAL_COUNT
ACTUAL_NATIVE_COUNT=10
TOTAL_NATIVE_COUNT=NATIVE_QUALIFICATION_COUNT+ACTUAL_NATIVE_COUNT
HOST_REFUSAL_COUNT=20

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def durable_bytes(path,raw):
    with path.open("xb") as output:
        output.write(raw);output.flush();os.fsync(output.fileno())

def canonical(values,k):
    words=[0]*CANONICAL_WORDS
    if len(values)!=k*(k+1)//2:
        raise ValueError("synthetic upper width")
    for t,value in enumerate(values):
        words[t]=((value>0)-(value<0))&U64
        magnitude=abs(value)
        for q in range(9):
            words[SLOTS+9*t+q]=magnitude&(BASE-1);magnitude>>=31
        if magnitude or words[SLOTS+9*t+8]>=32:
            raise ArithmeticError("synthetic oracle escaped 32-row nine-limb bound")
    return struct.pack("<5610Q",*words)

def packed(m,k,values):
    return struct.pack("<"+"Q"*(2+len(values)),m,k,*values)

def source_cases():
    cases=[]
    def add(name,rows,mode="ordinary"):
        cases.append((name,rows,mode))
    add("minimal_one",[[1]])
    add("minimal_zero",[[0]])
    add("full_zero_32x33",[[0]*33 for _ in range(32)])
    add("full_max_domain_32x33",[[(-1 if (r+j)%2 else 1)*MAX_Z for j in range(33)] for r in range(32)])
    add("max_shift_123",[[1<<123,-(1<<123),0]])
    add("odd53_shift_zero",[[MASK,-MASK,1]])
    add("negative_cross",[[3,-5]])
    add("exact_cross_cancellation",[[1<<123,1<<123],[1<<123,-(1<<123)]])
    add("borrow_keep_positive",[[1<<123,1<<123],[-1,1]])
    add("borrow_flip_negative",[[1,1],[-(1<<123),1<<123]])
    add("cancel_then_negative",[[1<<123,1],[-(1<<123),1],[-1,1]])
    add("zero_term_preserves_accumulator",[[2,3,0],[0,5,1],[0,0,0]])
    shifts=(0,1,30,31,32,61,62,71,72,92,93,123)
    add("coupled_shift_boundaries",[[(-1 if j%2 else 1)*((1<<min(53,124-s))-1)*(1<<s) for j,s in enumerate(shifts)]])
    add("shift_remainder_pair_grid",[[(-1 if (r+j)%2 else 1)*3*(1<<((r*19+j*31)%122)) for j in range(7)] for r in range(4)])
    add("highest_product_bit",[[1<<123]])
    add("top_limb_32_terms",[[MAX_Z] for _ in range(32)])
    add("negative_prefix_and_cancellation",[[MAX_Z,(-MAX_Z if r<17 else MAX_Z)] for r in range(32)])
    for index,(m,k) in enumerate(((1,2),(7,16),(28,33),(32,32))):
        rng=random.Random(202612312400+index)
        rows=[]
        for r in range(m):
            row=[]
            for j in range(k):
                if rng.randrange(17)==0:
                    row.append(0);continue
                shift=rng.randrange(124)
                bits=min(53,124-shift)
                odd=rng.randrange(1,1<<bits)|1
                row.append((-1 if rng.randrange(2) else 1)*(odd<<shift))
            rows.append(row)
        add("seeded_odd53_%d_%dx%d"%(index,m,k),rows)
    add("unaligned_input",[[1,-2,3],[4,0,-6],[-7,8,9]],"unaligned_input")
    add("unaligned_output",[[(-1 if (r+j)%2 else 1)*(1+r*7+j) for j in range(7)] for r in range(5)],"unaligned_output")
    add("unaligned_both",[[1<<123,0,-3],[0,-MASK,4],[5,6,0]],"unaligned_both")
    if len(cases)!=VALID_COUNT or len({x[0] for x in cases})!=VALID_COUNT:
        raise ValueError("frozen valid case roster")
    return cases

def refusal_cases():
    cases=[]
    def add(name,raw,core=1,abi=0,input_length=None,output_length=EXTENT,mode="ordinary"):
        cases.append({"name":name,"kind":"external_refusal","input_hex":raw.hex(),"mode":mode,
            "input_length":len(raw) if input_length is None else input_length,
            "output_length":output_length,"expected_abi":abi,"expected_core":core,
            "oracle":None,"m":None,"k":None})
    minimal=packed(1,1,[1])
    for label,m,k in (("m_zero",0,1),("m_high",33,1),("k_zero",1,0),
                      ("k_high",1,34),("m_u64",U64,1),("k_u64",1,U64)):
        add("dimension_"+label,packed(m,k,[]),core=2)
    for length in (0,8,15,16,23,25):
        add("input_length_"+str(length),minimal,input_length=length)
    for length in (0,8,EXTENT-8,EXTENT-1):
        add("output_length_"+str(length),minimal,output_length=length)
    add("abi_input_extent",minimal,abi=1,core=0,input_length=EXTENT+1)
    add("abi_output_extent",minimal,abi=1,core=0,output_length=EXTENT+1)
    add("abi_null_input",minimal,abi=2,core=0,mode="null_input")
    add("abi_null_output",minimal,abi=2,core=0,mode="null_output")
    add("abi_exact_alias",minimal,abi=4,core=0,mode="alias")
    add("abi_partial_overlap",minimal,abi=4,core=0,mode="partial_overlap")
    add("abi_input_address_wrap",minimal,abi=3,core=0,mode="input_address_wrap")
    add("abi_output_address_wrap",minimal,abi=3,core=0,mode="output_address_wrap")
    for bit in (61,62,63):
        add("reserved_bit_"+str(bit),packed(1,1,[1|(1<<bit)]),core=3)
    for label,word in (("shift",1<<53),("sign",1<<60),("sign_shift",(123<<53)|(1<<60))):
        add("noncanonical_zero_"+label,packed(1,1,[word]),core=4)
    for label,word in (("two",2),("max_even",(1<<53)-2)):
        add("even_mantissa_"+label,packed(1,1,[word]),core=5)
    for shift in (124,125,126,127):
        add("shift_"+str(shift),packed(1,1,[1|(shift<<53)]),core=6)
    for label,word in (("three_123",3|(123<<53)),
                       ("bits53_shift72",((1<<52)|1)|(72<<53)),
                       ("bits52_shift73",((1<<51)|1)|(73<<53))):
        add("coupled_"+label,packed(1,1,[word]),core=7)
    for label,word,core in (("reserved",1|(1<<61),3),("zero",1<<60,4),("coupled",3|(123<<53),7)):
        values=[1]*(32*33);values[-1]=word
        add("last_word_"+label,packed(32,33,values),core=core)
    if len(cases)!=REFUSAL_COUNT or len({x["name"] for x in cases})!=REFUSAL_COUNT:
        raise ValueError("frozen refusal case roster")
    return cases

def prepare(destination,bridge):
    started=time.monotonic();cpu=time.process_time();destination=Path(destination)
    cases=[];oracle_count=0;max_multiplications=0
    for name,rows,mode in source_cases():
        payload=bridge.encode_rows(rows);m=len(rows);k=len(rows[0])
        values=bridge.direct_unit_rowwise(rows);oracle_count+=1
        raw=canonical(values,k)
        oracle_name=name+".canonical.private.bin"
        durable_bytes(destination/oracle_name,raw)
        cases.append({"name":name,"kind":"valid","mode":mode,"input_hex":payload.hex(),
            "input_length":len(payload),"output_length":EXTENT,"expected_abi":0,"expected_core":0,
            "m":m,"k":k,"oracle":{"path":oracle_name,**identity(raw)},
            "nonzero_pair_products":sum(row[j]!=0 and row[l]!=0 for row in rows for j in range(k) for l in range(j,k)),
            "maximum_u64_digit_multiplies":4*m*k*(k+1)//2})
        max_multiplications+=4*m*k*(k+1)//2
    cases+=refusal_cases()
    fixture={"schema":"pft.hia-unit-f64-gram9-fixtures.v1","cases":cases,
        "valid_count":VALID_COUNT,"external_refusal_count":REFUSAL_COUNT,
        "native_qualification_count":NATIVE_QUALIFICATION_COUNT,"actual_native_count":ACTUAL_NATIVE_COUNT,
        "total_native_call_cap":TOTAL_NATIVE_COUNT,"host_refusal_count":HOST_REFUSAL_COUNT,
        "workspace_bytes":EXTENT,"canonical_words":CANONICAL_WORDS,"scratch_words":222,
        "address_wrap_case_covered":True,"partial_overlap_covered":True,
        "synthetic_direct_Gram_evaluations":oracle_count,
        "maximum_valid_u64_digit_multiplies":max_multiplications}
    raw=(json.dumps(fixture,sort_keys=True,separators=(",",":"))+"\n").encode()
    if len(raw)>4<<20:
        raise ValueError("fixture artifact FSIZE bound")
    durable_bytes(destination/"fixtures.private.json",raw)
    directory=os.open(destination,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:os.fsync(directory)
    finally:os.close(directory)
    return {"status":"UNIT_F64_GRAM9_FIXTURES_PREPARED_NOT_NATIVE",
        "fixture":identity(raw),"valid_cases":VALID_COUNT,"external_refusals":REFUSAL_COUNT,
        "synthetic_direct_bigint_Gram_evaluations":oracle_count,
        "actual_Gram_evaluations":0,"native_invocations":0,"HIA_verifier_calls":0,"HIA_compile_calls":0,
        "preparation_cpu_seconds":time.process_time()-cpu,"preparation_wall_seconds":time.monotonic()-started}

if __name__=="__main__":
    raise SystemExit("Generate only within the separately admitted supervised prepare phase.")
