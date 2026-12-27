#!/usr/bin/env python3
"""Verify immutable audit inputs and retained results; never run model code."""
import argparse,collections,datetime,fractions,gzip,hashlib,json,pathlib,subprocess,os
F=fractions.Fraction
def j(p,x):p.write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--repo",required=True);ap.add_argument("--ledger",required=True);ap.add_argument("--output",required=True);a=ap.parse_args()
 out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True);repo=pathlib.Path(a.repo)
 ledger=json.loads(pathlib.Path(a.ledger).read_text())
 def git(*args):return subprocess.check_output(["git","-C",str(repo),*args],env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"})
 commit="bf0c17bac93e3cabe991dc5b399316f579554117"
 evidence=[]
 for r in ledger:
  data=git("show",r["commit"]+":"+r["path"])
  sha=hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()
  if sha!=r["git_blob"]:raise ValueError("source object mismatch "+r["path"])
  if "fetched_content" in r and data.decode()!=r["fetched_content"]:raise ValueError("read content differs from Git "+r["path"])
  evidence.append({k:v for k,v in r.items() if k!="fetched_content"}|{"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data),"lines":len(data.decode().splitlines())})
 j(out/"SOURCE_REVIEW_LEDGER.json",evidence)
 results=[]
 for name in ("forward_tangent_edit_20261227/results/final_verified/QUALIFICATION.json","forward_reverse_cost_20261227/results/local/QUALIFICATION.json"):
  path="tools/hcsn/"+name;x=json.loads(git("show",commit+":"+path));bindings=[]
  for source,expected in x["source_identities"].items():
   data=git("show",commit+":tools/hcsn/"+source);actual=hashlib.sha256(data).hexdigest()
   bindings.append({"path":"tools/hcsn/"+source,"expected_sha256":expected,"actual_sha256":actual,"matches":actual==expected})
  if not all(v["matches"] for v in bindings):raise ValueError("retained source identity changed")
  results.append({"path":path,"passed_field":x["passed"],"checks":x["checks"],"bindings":bindings,"scope":x["scope"],"actual":x.get("actual"),
   "timing":x.get("timing"),"optimization":{k:{"elapsed_seconds":v["elapsed_seconds"],"losses":v["losses"],"retained_drift":v["retained_drift"],"trials":sum(len(h["trials"]) for h in v["history"])} for k,v in x.get("optimization",{}).items()},
   "work_totals":x["work"]["totals"],"training_work":x["work"].get("training_per_route")})
 j(out/"RETAINED_RESULT_BINDINGS.json",{"scope":"read-only byte/source and recorded scalar checks; not a new trajectory, solver or scientific experiment","results":results})
 # Exact arithmetic of the stated nonmonotone Euler counterexample.
 def gamma(v,h,increment):
  p=F(1,2);sigma=increment*increment;z=p*v[0]*increment/sigma-p*v[1]*increment/sigma
  return p*v[0]+p*v[1]-2*h*z
 counterexample={"baseline":str(gamma((F(0),F(0)),F(1),F(1))),"componentwise_larger":str(gamma((F(1),F(0)),F(1),F(1))),"clipped_to_tenth":str(max(F(-1,10),min(F(1,10),gamma((F(1),F(0)),F(1),F(1))))),"short_step":str(gamma((F(1),F(0)),F(1,16),F(1,4)))}
 if counterexample!={"baseline":"0","componentwise_larger":"-1/2","clipped_to_tenth":"-1/10","short_step":"1/4"}:raise ValueError("counterexample arithmetic changed")
 def rte(x):
  n,d=x.numerator,x.denominator;q,r=divmod(abs(n),d);q+=int(2*r>d or (2*r==d and q%2==1));return q if n>=0 else -q
 rounding={"rte_half_times_one":rte(F(1,2)),"rte_half_times_three":rte(F(3,2)),"integer_output_gap":rte(F(3,2))-rte(F(1,2)),"unrounded_discount_gap":str(F(1,2)*(3-1))}
 if rounding["integer_output_gap"]!=2 or rounding["unrounded_discount_gap"]!="1":raise ValueError("rounding example changed")
 j(out/"EXACT_SCOPE_CHECKS.json",{"scope":"independent rational/integer verification of two stated counterexamples only; no full Rust/HIA/BSDE or learning proof","euler_comparison":counterexample,"q32_raw_rounding":rounding})
 review_keys={(r["commit"],r["path"]) for r in evidence}
 rows=[]
 for raw in git("ls-tree","-r","-z",commit,"research").split(b"\0"):
  if raw:
   meta,path=raw.split(b"\t",1);mode,typ,oid=meta.decode().split();path=path.decode()
   if (commit,path) not in review_keys:rows.append({"path":path,"git_blob":oid,"status":"no_new_semantic_review_in_this_continuation","byte_coverage":"complete","structure_screening":"machine_only"})
 with (out/"REMAINING_RESEARCH.jsonl.gz").open("wb") as f:
  with gzip.GzipFile(filename="",mode="wb",fileobj=f,mtime=0) as z:
   for r in rows:z.write((json.dumps(r,sort_keys=True)+"\n").encode())
 levels=dict(collections.Counter(r["review_level"] for r in evidence))
 j(out/"REVIEW_COVERAGE.json",{"snapshot":commit,"source_records":len(evidence),"review_levels":levels,"research_review_records":sum(r["path"].startswith("research/") for r in evidence),"research_without_new_semantic_review":len(rows),"prior_reviews_not_subtracted":"Earlier branch/source reviews remain valid at their own object identities; no complete per-file semantic ledger was supplied, so not inferred from snapshots or grep hits.","scientific_models_executed":0,"new_quality_evaluations":0,"git_refs_moved":False})
 print(json.dumps({"verified_source_records":len(evidence),"retained_source_bindings":sum(len(r["bindings"]) for r in results),"counterexample_arithmetic":"passed","remaining_research_paths":len(rows),"review_levels":levels}))
if __name__=="__main__":main()
