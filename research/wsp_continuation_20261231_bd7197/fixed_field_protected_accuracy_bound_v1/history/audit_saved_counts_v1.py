"""Only join frozen saved records and count integer correctness; zero score/model calls."""
import gzip,hashlib,io,json,math,os,pathlib,struct,time,zipfile
ROOT=pathlib.Path("/workspace/scratch/bd719729a748/train_protection_ceiling_review_v1")
ACTUAL=pathlib.Path("/workspace/scratch/bd719729a748/fixed_field_consumer_actual_v1/actual_once")
STAGE=pathlib.Path("/workspace/scratch/bd719729a748/wsp_active_20270101/stage_a_v2_actual/TWO_PARAMETER_STAGE_A_COMPLETE.private.zip")
PINS={
"EVIDENCE_MANIFEST.json":(3037,"a2bff5895fc5357a441231453287080418e8a934a0fa4070af8c46445595e22d"),
"science/TRAIN_PREDICTIONS.jsonl":(529730,"6218c4ed4a8a888f9e76c57465b2b39d5d0a9c92839b35bea4daa5f98a089141"),
"science/TRAIN_EVALUATION.jsonl":(360264,"c6fe726493007541578f4a3702fdb06ad6daa110df1e773a4fe4135d39eb8369"),
"science/RESULT.json":(172596,"6afce08fa1c4c3f644559c1078a73d573e9798abd9a241f562d4b525a4f7ebc3")}
DP={
"TRAIN_EPISODES.jsonl.gz":(183544,"4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea"),
"ORIGINAL_CONSTRAINTS.json":(95551,"9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4"),
"POSTERIOR_FIT_RESULT.json":(113446,"2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718")}
def need(ok,label):
 if not ok:raise ValueError(label)
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def check(b,p):
 need((len(b),hashlib.sha256(b).hexdigest())==p,"EXACT_BYTES");return b
def loads(b):return json.loads(b,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("NONFINITE")))
def rows(b):
 a=[loads(x) for x in b.splitlines()];need(len(a)==384,"384ROWS");return a
def write(n,b):
 fd=os.open(ROOT/n,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
 try:
  v=memoryview(b)
  while v:
   k=os.write(fd,v);need(k>0,"WRITE_PROGRESS");v=v[k:]
  os.fsync(fd)
 finally:os.close(fd)
 return ident(b)
def main():
 start=time.monotonic()
 raw={n:check((ACTUAL/n).read_bytes(),p) for n,p in PINS.items()}
 manifest={v["path"]:v for v in loads(raw["EVIDENCE_MANIFEST.json"])["files"]}
 for n,p in PINS.items():
  if n!="EVIDENCE_MANIFEST.json":need((manifest[n]["bytes"],manifest[n]["sha256"])==p,"MANIFEST_PIN")
 archive=check(STAGE.read_bytes(),(748086,"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"))
 with zipfile.ZipFile(io.BytesIO(archive)) as z:
  need(len(z.namelist())==len(set(z.namelist()))==30,"ARCHIVE30")
  desc=loads(z.read("inputs/INPUT_DESCRIPTORS.json"))["data"]
  data={n:check(z.read("inputs/"+n),p) for n,p in DP.items()}
  for n,b in data.items():need(desc[n]==ident(b),"ORIGINAL_DESCRIPTOR")
 with gzip.GzipFile(fileobj=io.BytesIO(data["TRAIN_EPISODES.jsonl.gz"])) as z:expanded=z.read((4<<20)+1)
 need(len(expanded)<=4<<20,"GZIP_CAP")
 # JSON decoding of original mixed TRAIN also parses unused features/latent/old scores.
 # No such feature/latent/old-score value is used below.
 orig=rows(expanded);pred=rows(raw["science/TRAIN_PREDICTIONS.jsonl"]);ev=rows(raw["science/TRAIN_EVALUATION.jsonl"])
 old=loads(data["ORIGINAL_CONSTRAINTS.json"]);fit=loads(data["POSTERIOR_FIT_RESULT.json"]);reported=loads(raw["science/RESULT.json"])
 need(len({r["row_id"] for r in orig})==384,"UNIQUE_ROWS")
 roles=("parent","mixed_sign_control","nonnegative_residual","fixed_recovered")
 fields=tuple(r+"_"+s for r in ("hcsn","ewma") for s in roles)
 labels=[];acts=[];zeros={n:0 for n in fields}
 for i,(o,p,e) in enumerate(zip(orig,pred,ev)):
  need(o["split"]==p["split"]==e["split"]=="train" and p["index"]==e["index"]==i and o["row_id"]==p["row_id"]==e["row_id"],"ROW_JOIN")
  y=o["label"];need(type(y) is int and y in (-1,1) and e["terminal_label"]==y,"LABEL_JOIN")
  need(set(p["scores"])==set(e["payoffs"])==set(fields),"8_FIELDS")
  action={}
  for n in fields:
   s=p["scores"][n];b=bytes.fromhex(s["score_F64_le_hex"]);need(len(b)==8,"F64_BYTES")
   v=struct.unpack("<d",b)[0];need(math.isfinite(v) and v.hex()==s["score_hex"],"STORED_HEX")
   a=1 if v>0 else -1;need(type(s["action"]) is int and s["action"]==a,"STRICT_ACTION")
   need(type(e["payoffs"][n]) is int and e["payoffs"][n]==int(a==y),"PAYOFF")
   action[n]=a;zeros[n]+=int(v==0)
  labels.append(y);acts.append(action)
 out={};joins=[]
 for rep in ("hcsn","ewma"):
  o=old["probes"][rep];f=fit["probes"][rep]
  keys=("constraint_row_indices","constraint_row_ids","constraint_signs","constraint_roles","required_margins")
  need(all(len(o[k])==354 for k in keys),"354")
  for a,b in (("constraint_row_indices","old_constraint_row_indices"),("constraint_row_ids","old_constraint_row_ids"),("constraint_signs","constraint_signs"),("constraint_roles","constraint_roles"),("required_margins","required_margins")):need(o[a]==f[b],"FIT_PROVENANCE")
  ids=o["constraint_row_indices"];need(len(set(ids))==354 and all(type(i) is int and 0<=i<384 for i in ids),"INDICES")
  role_counts={};wrong=[];margins=[];signs={}
  for i,rid,s,role,m in zip(*(o[k] for k in keys)):
   need(orig[i]["row_id"]==rid and type(s) is int and s in (-1,1),"SIGN_ID")
   need(type(m) in (int,float) and math.isfinite(m) and m>0,"STRICT_POSITIVE_MARGIN")
   mh=float(m).hex();need(pred[i]["protection"][rep]==dict(row_id=rid,sign=s,role=role,required_margin_hex=mh),"PRED_PROTECTION")
   e=ev[i]["protected_contract"][rep]
   need(e["original_constraint_sign"]==s and e["original_role"]==role and e["original_required_margin_hex"]==mh,"EVAL_PROTECTION")
   a=acts[i][rep+"_nonnegative_residual"];b=acts[i][rep+"_fixed_recovered"]
   need(a==b==s and e["current_action"]==a and e["recovered_action"]==b and e["current_and_recovered_follow_constraint"] is True,"ACTUAL_ACTIONS")
   correct=int(s==labels[i]);need(e["constraint_sign_matches_truth"] is bool(correct),"SIGN_TRUTH")
   r=role_counts.setdefault(role,dict(rows=0,correct=0,wrong=0));r["rows"]+=1;r["correct"]+=correct;r["wrong"]+=1-correct
   if not correct:wrong.append(rid)
   margins.append(float(m));signs[i]=s
   joins.append(dict(representation=rep,index=i,row_id=rid,role=role,label=labels[i],sign=s,current_action=a,recovered_action=b,sign_correct=bool(correct),required_margin_hex=mh))
  groups={"all_train":tuple(range(384)),"protected":tuple(ids),"unprotected":tuple(i for i in range(384) if i not in signs)}
  need(len(groups["unprotected"])==30,"30_COMPLEMENT")
  for i in groups["unprotected"]:need(pred[i]["protection"][rep] is None and ev[i]["protected_contract"][rep] is None,"UNPROTECTED")
  counts={}
  for group,ii in groups.items():
   counts[group]={r:sum(acts[i][rep+"_"+r]==labels[i] for i in ii) for r in roles}
   sg=reported["evaluation"]["train"][rep]["groups"][group]
   need(sorted(sg["original_indices"])==sorted(ii),"SUMMARY_GROUP")
   for r in roles:need(sg["methods"][r]["rows"]==len(ii) and sg["methods"][r]["correct"]==counts[group][r],"INDEPENDENT_COUNTS")
  good=sum(s==labels[i] for i,s in signs.items());need(good+len(wrong)==354,"SIGN_PARTITION")
  out[rep]=dict(original_protected_rows=354,complement_rows=30,protected_signs_correct=good,protected_signs_wrong=len(wrong),role_counts=role_counts,field_correct_counts=counts,strict_positive_required_margin_count=len(margins),required_margin_min_hex=min(margins).hex(),required_margin_max_hex=max(margins).hex(),wrong_protected_row_ids=wrong,conditional_correct_count_ceiling=good+30,conditional_accuracy_ceiling=dict(numerator=good+30,denominator=384),conditional_minimum_errors=len(wrong),attainability_proved=False)
 rb=b"".join((json.dumps(v,sort_keys=True,separators=(",",":"))+"\n").encode() for v in joins)
 rid=write("ROW_JOIN.private.jsonl",rb)
 result=dict(schema="hepta.train-protection-ceiling.saved-count-review.v1",review_pass=True,saved_result_bindings={n:ident(b) for n,b in raw.items()},original_stage_archive=ident(archive),original_data_bindings={n:ident(b) for n,b in data.items()},summaries=out,zero_scores_all_train=zeros,saved_score_words_parsed=3072,saved_payoffs_checked=3072,original_labels_joined=384,protected_metadata_joins=708,rows_custody=rid,C_score_calls=0,new_predictions=0,model_calls=0,solver_calls=0,field_array_decodes=0,H_processes=0,original_mixed_train_json_decoded=True,unused_mixed_fields_not_a_fresh_blindness_claim=True,elapsed_before_result_write=time.monotonic()-start)
 write("SAVED_COUNTS_REVIEW.json",(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode())
 d=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(d)
 finally:os.close(d)
 print(json.dumps(dict(review_pass=True,summaries=out,C_score_calls=0),ensure_ascii=False))
if __name__=="__main__":main()
