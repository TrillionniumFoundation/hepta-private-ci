import json,hashlib,struct,os,time
from pathlib import Path
root=Path("/private/tmp/hepta-online-schur-qualification-results-d01ae8c518bc-v1/online-schur-qualification-v1/execution-bundle-v1")
out=Path("/private/tmp/hepta-online-identical-feature-batch-d01ae8c518bc-v2/output-bound-review-v3")
out.mkdir(exist_ok=False)
raw=(root/"execution-v1/STAGES.json").read_bytes()
assert hashlib.sha256(raw).hexdigest()=="f7c3ca2858d1fa6c0172eef8b9aaf7bf617ece2d77929310fefd7d48d65996bd"
stages=json.loads(raw)
selected=[]
for s in stages:
 if any(s["label"].endswith("."+x) for x in ("keep_shard","held_shard","base_factor","full_factor","weighted_shard","weighted_factor","prior_keep_shard","prior_held_shard","prior_base_factor","prior_full_factor")):
  selected.append({k:s[k] for k in ("label","status","max_numerator_bits","max_denominator_bits")})
def ints(v):
 if type(v) in (int,str): yield int(v)
 elif isinstance(v,list):
  for x in v:yield from ints(x)
def bytelength(n):return max(1,(abs(n).bit_length()+7)//8)
cells=[]
for cell in (4,5,6,7):
 m=json.loads((root/("reference/cell_%d/INTEGER_MOMENTS.json"%cell)).read_bytes())
 vals=list(ints(m["K"]))+list(ints(m["q"]))+[int(m["c"])]
 integer_size=sum(10+bytelength(n) for n in vals)
 red=(root/("execution-v1/cell_%d/BASELINE_REDUCED.exactbin"%cell)).read_bytes()
 old=b"HEPTA-SCHUR-Q1\0";new=b"HEPTA-SCHUR-IDENTICAL-Q2\0"
 assert red.startswith(old)
 cells.append({"cell":cell,"moments_scalar_count":len(vals),"integer_moment_bits":max(abs(n).bit_length() for n in vals),"one_moments_encoded_bytes":integer_size,"saved_reduced_encoded_bytes":len(red),"exact_new_full_state_bytes_if_equal_saved":len(new)+2*integer_size+len(red)-len(old),"d":m["column_exponents"],"dy":m["target_exponent"]})
template={"key":"fixed-round0/cell4/sample00/tick00","row_sha256":"0"*64,"weight":{"numerator_hex":"1","denominator_hex":"1"}}
one=len((json.dumps([template],sort_keys=True,indent=2)+"\n").encode())
two=len((json.dumps([template,template],sort_keys=True,indent=2)+"\n").encode())
report={"scope":"saved metadata and serialization length only; no mathematical module import or solve","source_stages_sha256":hashlib.sha256(raw).hexdigest(),"selected_stages":selected,"cells":cells,"members_template_one":one,"members_template_two":two,"members2560_same_fixed_keylength_bytes":one+2559*(two-one),"models":0,"solvers":0,"gram_rebuild":0}
b=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode();(out/"SAVED_BIT_WIDTHS_AND_LENGTHS.json").write_bytes(b)
print(json.dumps({"path":str(out/"SAVED_BIT_WIDTHS_AND_LENGTHS.json"),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"report":report},sort_keys=True))
