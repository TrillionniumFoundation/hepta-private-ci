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
support=[]
for lp_index in (27,34,157,173,190,215,233):
 k=lp_index-13
 original_index=constraints["constraint_row_indices"][k]
 rid=constraints["constraint_row_ids"][k]
 sign=constraints["constraint_signs"][k]
 actual=train[original_index]
 assert actual["row_id"]==rid and type(sign) is int and sign in (-1,1)
 assert type(actual["label"]) is int and actual["label"] in (-1,1)
 item={"LP_index":lp_index,"protected_position":k,"original_TRAIN_index":original_index,
       "row_id":rid,"role":constraints["constraint_roles"][k],"protected_sign":sign,
       "existing_TRAIN_label":actual["label"],"protected_sign_matches_TRAIN_label":sign==actual["label"],
       "required_margin_JSON_token":constraints["required_margins"][k]}
 for key in ("family","seed","pair_id","mirror","kind","source"):
  if key in actual and type(actual[key]) in (str,int,bool,type(None)):item["original_"+key]=actual[key]
 support.append(item)
truth=train[109]
assert truth["row_id"]==24020109
truth_meta={k:v for k,v in truth.items() if k in ("row_id","label","family","seed","pair_id","mirror","kind","source") and type(v) in (str,int,bool,type(None))}
after=p.read_bytes();assert after==raw
print(json.dumps({"schema":"hepta.train30.original-metadata-support-extraction.v1",
 "archive_path":str(p),"archive_bytes":len(raw),"archive_sha256":hashlib.sha256(raw).hexdigest(),
 "original_members_read":["inputs/ORIGINAL_CONSTRAINTS.json","inputs/TRAIN_EPISODES.jsonl.gz"],
 "TRAIN_JSON_rows_lexically_parsed":384,"float_tokens_retained_as_strings":True,
 "numeric_feature_array_decode":0,"NPY_NPZ_members_opened":0,
 "LP_solver_model_consumer_RNG_calls":0,"support_rows":support,
 "unique_truth":truth_meta,"original_archive_before_after_equal":True},ensure_ascii=False))
