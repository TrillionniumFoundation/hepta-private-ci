import hashlib,json,math,pathlib
from fractions import Fraction
path=pathlib.Path("/home/qian-qi/work/ndu-optional-originals-audit-29c21622-20261225/SAVED_NUMERICAL_READBACK_V1.json")
raw=path.read_bytes()
expected="f041954a7c1c7e3e91805b76095808194ff618bddc8db6d48d72a42957227e1f"
if len(raw)!=104476 or hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("input identity")
doc=json.loads(raw)
atoms=doc["joint_law"]["atoms"]
expected_keys={(i,b,y,k) for i in range(2) for b in range(3) for y in range(3) for k in range(10)}
seen=set();groups={};bits={"weight":0,"reward":0};all_positive=True;exponent_domain=True
for row in atoms:
 if type(row) is not list or len(row)!=7:raise ValueError("row shape")
 i,b,y,k,w,work,r=row
 if any(type(v)is not int for v in (i,b,y,k,work)):raise ValueError("indices")
 key=(i,b,y,k)
 if key not in expected_keys or key in seen:raise ValueError("support")
 if work!=(20 if b==0 else 37):raise ValueError("work")
 seen.add(key)
 group=str(i)+":"+("stop20" if b==0 else "query37")
 groups[group]=groups.get(group,0)+1
 for name,v in (("weight",w),("reward",r)):
  if type(v) not in (int,float) or not math.isfinite(v):raise ValueError("type/finite")
  q=Fraction(v)
  bits[name]=max(bits[name],abs(q.numerator).bit_length(),q.denominator.bit_length())
 all_positive=all_positive and w>0
 exponent_domain=exponent_domain and abs(Fraction(4)*Fraction(r))<=8
result={"kind":"read-only old-input identity/shape/domain inspection; no new bound",
 "input_path":str(path),"input_bytes":len(raw),"input_sha256":expected,
 "prior_readback_passed":doc.get("passed") is True,"atoms":len(atoms),"support_complete":seen==expected_keys,
 "group_counts":groups,"maximum_fraction_bit_lengths":bits,"strictly_positive_masses":all_positive,
 "all_exponents_in_registered_domain":exponent_domain,"all_numeric_words_within_64_bit_input_gate":max(bits.values())<=64,
 "new_exponential_bound_calls":0,"new_normalized_moment_calls":0,"new_CE_or_gap_calls":0,"scientific_source_imports":0}
print(json.dumps(result,sort_keys=True))