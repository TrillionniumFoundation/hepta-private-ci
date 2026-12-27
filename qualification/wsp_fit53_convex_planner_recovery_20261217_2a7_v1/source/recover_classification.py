#!/usr/bin/env python3
"""New read-only recovery audit; not a scientific replay or old output clone."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import argparse,gzip,hashlib,json,os,stat,time,traceback,zipfile

ARCHIVE_SHA="abbd17fa389f1b155f0a89b744cd80b877b3df20fa2bc81ff662df6f501d7dce"
ARCHIVE_BYTES=69732150
MANIFEST_SHA="83e7f21bf9c537045e6bba9e9c3fe65b25ed3bd9bb2ea049dfaaebe19712690b"
PROTOCOL_SHA="202bec78bee62913d845d619fb31fd7c11870f3749053a422d84037f0ea34e91"
WORLD_SCOPE_SHA="13cb6f9a455661c67adcd127704839fbceaf8fc98cb1dcce8b0e0775f0fd4c7b"
OBSERVED={
 "already_exact_affine":236,
 "exact_affine_after_analytic_logit_threshold":40,
 "terminal_beats_continuation_exact_convex_on_existing_domain":14,
 "continuation_beats_terminal_exact_convex_on_existing_domain":6,
 "continuation_beats_terminal_sign_not_certified":206,
 "continuation_beats_terminal_wrong_sign_nonconvex_row":6}
NAMES=("STOP","WAIT","READ","REPAIR","SUBMIT0","SUBMIT1")
BETA=(0,0,0,0,-1,1);CONT={1,2,3};TERM={4,5}

def sha(b):return hashlib.sha256(b).hexdigest()
def canon(x):return (json.dumps(x,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
def write(path,b):
 with path.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def interval(x,n=6):
 x=F(x)
 if not 0<=x<1:raise ValueError("atanh domain")
 lo=2*sum((x**(2*k+1)/(2*k+1) for k in range(n)),F(0))
 hi=lo+2*x**(2*n+1)/((2*n+1)*(1-x*x))
 return lo,hi

def main(a,out):
 start=time.monotonic()
 if not a.is_dir() or a.is_symlink():raise ValueError("restored source directory")
 receipt_path=Path("/tmp/wsp2a7-repair161-unpack-v1/RESTORATION.json")
 receipt_raw=receipt_path.read_bytes()
 if sha(receipt_raw)!="061b52aba42aca3fdd4c14731be7672bbfd236a21e9b16ed2e6bb95156750c9b":raise ValueError("parent restoration receipt")
 receipt=json.loads(receipt_raw)
 if receipt["destination"]!=str(a) or receipt["archive_sha256"]!=ARCHIVE_SHA or receipt["scientific_manifest_sha256"]!=MANIFEST_SHA:raise ValueError("restoration binding")
 targets=["SCIENTIFIC_OUTPUT_MANIFEST.json","PROTOCOL_FROZEN.json","WORLD_SCOPE.json",
  "source/joint_curvature_compiler.py","source/rigorous_tanh.py","source/reach_constraints.py",
  "source/original.py","inputs/original_sources/joint_deploy.py"]
 for arm in ("root_selected","saved_gate"):
  for k in (1,2,3):
   targets.extend(f"output/{arm}/candidate_{k:02d}/{n}" for n in
    ("EXACT_COEFFICIENTS.json.gz","STATE_CONSTRAINTS.private.json.gz"))
 data={};ledger=[]
 for name in targets:
  p=a/name
  if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(a.resolve()):raise ValueError("regular contained restored member")
  if p.stat().st_size>2000000:raise ValueError("bounded source member")
  raw=p.read_bytes();data[name]=raw;ledger.append({"path":name,"bytes":len(raw),"sha256":sha(raw)})
 if sum(r["bytes"] for r in ledger)!=619467:raise ValueError("same20 read extent")
 for name,pin in (("SCIENTIFIC_OUTPUT_MANIFEST.json",MANIFEST_SHA),("PROTOCOL_FROZEN.json",PROTOCOL_SHA),("WORLD_SCOPE.json",WORLD_SCOPE_SHA)):
  if sha(data[name])!=pin:raise ValueError("sealed declaration "+name)
 records={r["path"]:r for r in json.loads(data["SCIENTIFIC_OUTPUT_MANIFEST.json"])["files"]}
 crossed=0
 for row in ledger:
  if row["path"].startswith(("output/","source/","inputs/")):
   if records[row["path"]]!=row:raise ValueError("sealed source/row manifest")
   crossed+=1
 protocol={"schema":"convexity-recovery-read-only-v1","restored_source_root":str(a),"archive":{"bytes":ARCHIVE_BYTES,"sha256":ARCHIVE_SHA,"full_archive_rehashed_by_this_program":False},"parent_restoration_receipt_sha256":sha(receipt_raw),
  "sealed_scientific_manifest_sha256":MANIFEST_SHA,"source_sha256":sha(Path(__file__).read_bytes()),
  "original_read_protocol_sha256_observed_before_outage":"9fdef526a66f5bc15ed70905f2347ae23e02384504a91e2b2e2a9a35061c1f8f",
  "this_is_original_read_output":False,"original_classification_code_and_outputs_not_recovered":True,
  "source_is_new_reconstruction":True,"scientific_calls":dict(Actor=0,solver=0,training=0,new_world=0,entropy=0,policy_value_DP=0),
  "input_ledger":ledger,"source_files_read_only_not_imported":True,"old0_024seconds_not_reused":True}
 write(out/"RECOVERY_READ_PROTOCOL.json",canon(protocol))
 counts=Counter();pairs=Counter();domain_counts=Counter();groups_seen={};unique={};rows_out=[];groups_out=[];problems=[]
 max_abs_center=F(0);max_abs_trust_endpoint=F(0)
 for arm in ("root_selected","saved_gate"):
  for k in (1,2,3):
   key=f"{arm}/candidate_{k:02d}";base="output/"+key+"/"
   c=json.loads(gzip.decompress(data[base+"EXACT_COEFFICIENTS.json.gz"]))
   s=json.loads(gzip.decompress(data[base+"STATE_CONSTRAINTS.private.json.gz"]))
   m=F(c["margin"]);rho=F(c["rho"])
   if (m,rho,F(c["head_radius_squared"]))!=(F(1,16384),F(1),F(16)):raise ValueError("old margin/trust/radius")
   cs=c["centers"];choices=s["choices"];rr=c["rows"]
   if len(cs)!=len(choices) or len(rr)!=s["comparison_constraints"]:raise ValueError("group/comparison extent")
   bygroup={i:[] for i in range(len(cs))}
   for row in rr:
    if row["group"]!=row["group_index"] or F(row["margin"])!=m:raise ValueError("comparison index")
    bygroup[row["group"]].append(row)
   domains={};pair_redundant=0;tangent_eligible=0
   for i,(center,ch) in enumerate(zip(cs,choices)):
    if center["group"]!=i or ch["group"]!=i:raise ValueError("group order")
    if any(center[n]!=ch[n] for n in ("members","safe","witness")):raise ValueError("same semantic witness")
    unsafe=set(center["legal"])-set(center["safe"])
    if len(bygroup[i])!=len(unsafe) or {r["unsafe"] for r in bygroup[i]}!=unsafe:raise ValueError("complete unsafe set")
    if any(r["witness"]!=center["witness"] for r in bygroup[i]):raise ValueError("fixed witness")
    z0=F(center["interval"]["z0"]);low=z0-rho;high=z0+rho
    max_abs_center=max(max_abs_center,abs(z0));max_abs_trust_endpoint=max(max_abs_trust_endpoint,abs(low),abs(high))
    pos=low>=0;neg=high<=0;reasons=[]
    if pos:reasons.append("trust_nonnegative")
    if neg:reasons.append("trust_nonpositive")
    for row in bygroup[i]:
     w,u=row["witness"],row["unsafe"]
     if w not in CONT and u not in CONT:
      b=BETA[w]-BETA[u]
      if b>0:pos=True;reasons.append("positive_terminal_threshold")
      elif b<0:neg=True;reasons.append("negative_terminal_threshold")
      else:raise ValueError("terminal beta")
    if pos and neg:raise ValueError("contradictory explicit scalar domain")
    domain="nonnegative" if pos else "nonpositive" if neg else "no_single_sign_certified"
    domains[i]=domain;domain_counts[domain]+=1
    witness=center["witness"]
    if witness in TERM and 0 in unsafe and (9-witness) in unsafe:pair_redundant+=1
    gkey=ch["key_sha256"];identity=(str(z0),tuple(center["reference_q"]))
    if gkey in groups_seen and groups_seen[gkey]!=identity:raise ValueError("same alias reference changed")
    groups_seen[gkey]=identity
    groups_out.append({"problem":key,"group":i,"key_sha256":gkey,"global_members":ch["global_members"],
      "witness":witness,"safe":center["safe"],"legal":center["legal"],"domain":domain,"domain_reasons":reasons,
      "exact_trust_interval":[str(low),str(high)],"anchor_logit":str(z0)})
   local=Counter()
   for j,row in enumerate(rr):
    w,u,i=row["witness"],row["unsafe"],row["group"];beta=BETA[w]-BETA[u];domain=domains[i]
    if beta!=row["beta"] or w==u:raise ValueError("beta identity")
    if beta==0:kind="already_exact_affine"
    elif w not in CONT and u not in CONT:kind="exact_affine_after_analytic_logit_threshold"
    elif w in TERM and u in CONT:
     want="nonnegative" if BETA[w]>0 else "nonpositive"
     kind="terminal_beats_continuation_"+("exact_convex_on_existing_domain" if domain==want else
       "sign_not_certified" if domain=="no_single_sign_certified" else "wrong_sign_nonconvex_row")
    elif w in CONT and u in TERM:
     want="nonpositive" if BETA[u]>0 else "nonnegative"
     kind="continuation_beats_terminal_"+("exact_convex_on_existing_domain" if domain==want else
       "sign_not_certified" if domain=="no_single_sign_certified" else "wrong_sign_nonconvex_row")
    else:raise ValueError("unclassified")
    tangent=False
    if kind.endswith("wrong_sign_nonconvex_row"):
     z0=F(cs[i]["interval"]["z0"])
     anchor_in_domain=(domain=="nonnegative" and z0>=0) or (domain=="nonpositive" and z0<=0)
     if anchor_in_domain:
      tangent=True;tangent_eligible+=1
    counts[kind]+=1;local[kind]+=1;pairs[f"{NAMES[w]}>{NAMES[u]}"]+=1
    rid=(choices[i]["key_sha256"],w,u,str(m))
    unique.setdefault(rid,set()).add(kind)
    rows_out.append({"problem":key,"row":j,"group":i,"group_key_sha256":choices[i]["key_sha256"],
      "witness":w,"unsafe":u,"kind":kind,"domain":domain,"certified_tangent_rule_eligible":tangent})
   if s["total_constraints"]!=len(rr)+2*len(cs)+1:raise ValueError("full row count")
   problems.append({"problem":key,"groups":len(cs),"states":len(s["ids"]),"comparison_rows":len(rr),
    "all_constraints":s["total_constraints"],"classification":dict(local),
    "opposite_terminal_redundancies_given_STOP_threshold":pair_redundant,
    "certified_tangent_rule_eligible":tangent_eligible})
 thresholds={}
 for m in (F(1,16384),F(1,32768)):
  thresholds[str(m)]={str(beta):[str(x) for x in interval(m/beta)] for beta in (1,2)}
 m=F(1,16384);lo,hi=interval(m);qcp=hi/2-hi*hi/10-m
 loglo,loghi=interval(F(1,3),32)
 if not 0<lo<hi<1 or qcp>=0 or loghi>=F(7,10) or F(3,5)-F(5,9)!=F(2,45):raise ValueError("symbolic certificate")
 match=dict(counts)==OBSERVED
 result={"schema":"convexity-recovery-read-result-v1","status":"PASS_REPRODUCED_OBSERVED_COUNTS" if match else "COUNT_MISMATCH_RETAINED",
  "recovery_is_new_read_only_execution":True,"original_classification_output_sha256":None,
  "archive_sha256":ARCHIVE_SHA,"sealed_scientific_manifest_sha256":MANIFEST_SHA,
  "source_sha256":sha(Path(__file__).read_bytes()),"read_files":len(ledger),"read_bytes":sum(x["bytes"] for x in ledger),
  "sealed_crosschecks":crossed,"classifications":dict(counts),"all_comparisons":sum(counts.values()),
  "all_constraints":sum(x["all_constraints"] for x in problems),"unique_groups":len(groups_seen),"unique_rows":len(unique),
  "unique_classifications":dict(Counter("|".join(sorted(v)) for v in unique.values())),
  "group_domains":dict(domain_counts),"pairs":dict(pairs),"problems":problems,
  "known_redundant_opposite_rows":sum(x["opposite_terminal_redundancies_given_STOP_threshold"] for x in problems),
  "tangent_rule_eligible":sum(x["certified_tangent_rule_eligible"] for x in problems),
  "actual_saved_oracle_domain":{"maximum_absolute_center_exact":str(max_abs_center),"maximum_absolute_trust_endpoint_exact":str(max_abs_trust_endpoint),"maximum_absolute_trust_endpoint_display":float(max_abs_trust_endpoint),"all_current_trust_logits_within_existing_abs64_oracle":max_abs_trust_endpoint<=64},
  "match_preoutage_observed_counts":match,"scientific_calls":protocol["scientific_calls"],
  "newest_challenge_read":False,"wall_seconds_new_recovery_only":time.monotonic()-start,
  "limitation":"Uses sealed saved exact-H/mask keys and coefficient metadata; no H recomputation, new policy or optimization"}
 detail={"groups":groups_out,"rows":rows_out}
 symbolic={"atanh_intervals":thresholds,"abstract_old_margin_strict_upper":str(qcp),
   "abstract_old_margin_upper_display":float(qcp),"nonconvex_midpoint_violation":"2/45",
   "log2_interval":[str(loglo),str(loghi)],"nonconvex_endpoint_norm_squared_upper":"4369/8100",
   "not_an_actual_new_checkpoint":True}
 for name,obj in (("RESULT.json",result),("READ_LEDGER.json",ledger),("SYMBOLIC_CERTIFICATES.json",symbolic)):
  write(out/name,canon(obj))
 write(out/"CLASSIFICATIONS.private.json.gz",gzip.compress(canon(detail),mtime=0))
 receipts=[]
 for p in sorted(out.iterdir()):
  if p.is_file():
   b=p.read_bytes();receipts.append({"name":p.name,"bytes":len(b),"sha256":sha(b)})
 write(out/"OUTPUT_MANIFEST.json",canon({"schema":"new-recovery-read-output-v1","files":receipts}))
 print(json.dumps({"status":result["status"],"comparisons":result["all_comparisons"],"unique":result["unique_rows"],
  "tangent_rows":result["tangent_rule_eligible"],"new_wall":result["wall_seconds_new_recovery_only"],
  "result_sha256":sha((out/"RESULT.json").read_bytes()),"output_manifest_sha256":sha((out/"OUTPUT_MANIFEST.json").read_bytes())},sort_keys=True))

if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--oldroot",required=True);parser.add_argument("--out",required=True);args=parser.parse_args()
 out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
 try:main(Path(args.oldroot),out)
 except BaseException as error:
  write(out/"FAILURE.json",canon({"error":repr(error),"traceback":traceback.format_exc(),"scientific_calls":0,
   "new_recovery_attempt_failed_not_original_science":True}))
  raise
