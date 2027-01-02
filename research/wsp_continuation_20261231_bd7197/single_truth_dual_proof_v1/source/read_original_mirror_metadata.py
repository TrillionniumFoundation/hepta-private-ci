import gzip,hashlib,io,json,pathlib,zipfile
p=pathlib.Path("/workspace/scratch/bd719729a748/wsp_active_20270101/stage_a_v2_actual/TWO_PARAMETER_STAGE_A_COMPLETE.private.zip")
raw=p.read_bytes()
assert len(raw)==748086 and hashlib.sha256(raw).hexdigest()=="6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"
with zipfile.ZipFile(io.BytesIO(raw)) as z:
 c_raw=z.read("inputs/ORIGINAL_CONSTRAINTS.json")
 t_raw=z.read("inputs/TRAIN_EPISODES.jsonl.gz")
assert len(c_raw)==95551 and hashlib.sha256(c_raw).hexdigest()=="9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4"
assert len(t_raw)==183544 and hashlib.sha256(t_raw).hexdigest()=="4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea"
def no_constant(x):raise ValueError("NONFINITE_JSON")
decode=lambda b:json.loads(b,parse_float=str,parse_constant=no_constant)
constraints=decode(c_raw)["probes"]["hcsn"]
with gzip.GzipFile(fileobj=io.BytesIO(t_raw)) as g:expanded=g.read(8*1024*1024+1)
assert len(expanded)<=8*1024*1024
lines=expanded.splitlines();assert len(lines)==384
train=[decode(line) for line in lines]
assert len(constraints["constraint_row_indices"])==354

by_id={row["row_id"]:i for i,row in enumerate(train)}
assert len(by_id)==384
position_by_id={rid:k for k,rid in enumerate(constraints["constraint_row_ids"])}
assert len(position_by_id)==354
wrong=[]
for k,rid in enumerate(constraints["constraint_row_ids"]):
 i=constraints["constraint_row_indices"][k]
 assert train[i]["row_id"]==rid
 sign=constraints["constraint_signs"][k];label=train[i]["label"]
 assert type(sign) is int and sign in (-1,1) and type(label) is int and label in (-1,1)
 if sign!=label:
  wrong.append({"row_id":rid,"TRAIN_index":i,"role":constraints["constraint_roles"][k],
   "kind":train[i]["kind"],"seed":train[i]["seed"],"mirror":train[i]["mirror"],
   "protected_sign":sign,"label":label})
assert len(wrong)==22
pairs=[]
for seed_id in (12110023,12110052):
 subset=[row for row in wrong if row["seed"]==seed_id]
 assert len(subset)==2 and {row["mirror"] for row in subset}=={-1,1}
 details=[]
 for row in subset:
  rid=row["row_id"];k=position_by_id[rid]
  details.append(dict(row,protected_position=k,LP_domain_index=k+13,
   required_margin_JSON_token=constraints["required_margins"][k]))
 pairs.append({"seed":seed_id,"two_wrong_dynamic_rows":details})
after=p.read_bytes();assert after==raw
print(json.dumps({"schema":"hepta.train30.saved-wrong-guard-mirror-metadata.v1",
 "archive_path":str(p),"archive_bytes":len(raw),"archive_sha256":hashlib.sha256(raw).hexdigest(),
 "original_members_read":["inputs/ORIGINAL_CONSTRAINTS.json","inputs/TRAIN_EPISODES.jsonl.gz"],
 "TRAIN_JSON_rows_lexically_parsed":384,"float_tokens_retained_as_strings":True,
 "numeric_feature_array_decode":0,"NPY_NPZ_members_opened":0,
 "LP_solver_model_consumer_RNG_calls":0,"wrong_guard_membership":wrong,
 "support_seed_mirror_pairs":pairs,"halfspace_coefficient_equality_evaluated":False,
 "original_archive_before_after_equal":True},ensure_ascii=False))
