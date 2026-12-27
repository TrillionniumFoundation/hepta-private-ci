#!/usr/bin/env python3
"""Offline identity and selected stored-result checks; no model execution."""
import argparse,hashlib,json,os,pathlib,subprocess
def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--repo",type=pathlib.Path,required=True)
 ap.add_argument("--ledger",type=pathlib.Path,default=pathlib.Path(__file__).resolve().parent/"evidence/LATEST_INCREMENT.json")
 ap.add_argument("--output",type=pathlib.Path,required=True)
 a=ap.parse_args();ledger=json.loads(a.ledger.read_text());head=ledger["head"];base=ledger["base"]
 env={**os.environ,"GIT_NO_LAZY_FETCH":"1","GIT_TERMINAL_PROMPT":"0"}
 def git(*args):return subprocess.check_output(["git","-C",str(a.repo),*args],env=env)
 def data(path):return git("show",head+":"+path)
 changes=git("diff","--name-only","-z",base,head).decode().split("\0");changes=[x for x in changes if x]
 assert sorted(changes)==sorted(x["path"] for x in ledger["all_changed_blobs"])
 for entry in ledger["all_changed_blobs"]:
  raw=data(entry["path"]);oid=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
  assert oid==entry["git_blob"] and len(raw)==entry["bytes"] and hashlib.sha256(raw).hexdigest()==entry["sha256"],entry["path"]
 for entry in ledger["source_records"]:
  raw=data(entry["path"]);assert hashlib.sha256(raw).hexdigest()==entry["sha256"] and len(raw)==entry["bytes"]
 result={"scope":"Complete bytes of the recorded 40-path increment plus stored-source and NPZ byte identities; selected JSON fields only. No model, derivative, factorization, scientific rerun or NPZ-array replay.","base":base,"head":head,"changed_paths":len(changes),"full_text_source_records":len(ledger["source_records"]),"qualification_records":[],"source_binding_checks":0}
 for name in ("feasible_target_control_20261227","pareto_shared_control_20261227","curvature_pareto_control_20261227"):
  prefix="tools/hcsn/"+name+"/results/prespecified/";path=prefix+"QUALIFICATION.json";raw=data(path);q=json.loads(raw)
  identities=[]
  for rel,sha in q["source_identities"].items():
   source="tools/hcsn/"+rel;actual=hashlib.sha256(data(source)).hexdigest();assert sha==actual,source
   identities.append({"path":source,"sha256":actual,"matches":True})
  npz=data(prefix+"TRAJECTORIES.npz");npz_hash=hashlib.sha256(npz).hexdigest();assert npz_hash==q["artifacts"]["trajectories_sha256"]
  fields=["passed","checks","channel_losses","accepted_updates","retention","training_work.totals","training_history.coefficient","training_history.alpha","training_history.trials.length","source_identities","artifacts.trajectories_sha256"]
  row={"path":path,"git_blob":git("rev-parse",head+":"+path).decode().strip(),"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"url":"https://github.com/TrillionniumFoundation/hepta-private-ci/blob/"+head+"/"+path,"review_level":"semantic_selected_fields","selected_fields":fields,"recorded_passed":q["passed"],"recorded_checks":q["checks"],"channel_losses":q["channel_losses"],"accepted_updates":q["accepted_updates"],"retention":q["retention"],"training_totals":q["training_work"]["totals"],"source_bindings":identities,"npz_sha256":npz_hash,"npz_bytes":len(npz),"coefficient":[x.get("coefficient") for x in q["training_history"]],"alphas":[x.get("alpha") for x in q["training_history"]],"candidate_counts":[len(x["trials"]) for x in q["training_history"]]}
  result["qualification_records"].append(row);result["source_binding_checks"]+=len(identities)
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with a.output.open("x") as f:json.dump(result,f,indent=2,sort_keys=True);f.write("\n")
 print(json.dumps({"changed_paths":len(changes),"full_text_source_records":len(ledger["source_records"]),"selected_qualification_records":len(result["qualification_records"]),"source_binding_checks":result["source_binding_checks"],"npz_byte_bindings":3,"scientific_reruns":0}))
if __name__=="__main__":main()
