"""Read retained CI V2 only; no Rust, solver, formatter or model."""
import hashlib,json,re,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
root=Path("/home/agent/ndu-r399-production-ci-v2-original-53271964125")
checks=0
def need(condition,label):
 global checks
 checks+=1
 if not condition:raise AssertionError(label)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
archive=(root/"NDU_Production_CI_V2_53271964125_Original.zip").read_bytes()
need(pin(archive)=={"bytes":8988442,"sha256":"043fca69237620a249931613d4c9fe44ca3f33fdebc4c2500a7ac48947371e79"},"archive")
r=json.loads((root/"RESULT.original.json").read_bytes())
config=Path("/home/agent/ndu-r399-root-v12/CI_V2_CONTROL_CONFIG.source.json").read_bytes()
need(pin(config)=={"bytes":10605,"sha256":"e70eb4dcb9eddf70d07fdb7838397739c8eb8765f717260202686d3da65a8745"},"frozen config")
cfg=json.loads(config)
with zipfile.ZipFile(root/"NDU_Production_CI_V2_53271964125_Original.zip") as z:
 names=z.namelist()
 need(len(names)==len(set(names))==313,"complete unique members")
 need(z.read("RESULT.json")== (root/"RESULT.original.json").read_bytes(),"full original RESULT")
 need(len(r["file_prefixes"])==312,"all original prefixes")
 need({f["name"] for f in r["file_prefixes"]}==set(names)-{"RESULT.json"},"prefix coverage")
 for f in r["file_prefixes"]:
  need(pin(z.read(f["name"]))=={"bytes":f["bytes"],"sha256":f["sha256"]},f["name"])
  need(f["closed"] is True and f["fsync_complete"] is True and not f["errors"],"complete prefix "+f["name"])
 need(r["status"]=="FAILED_OR_INCOMPLETE" and not r["retention_failed"] and not r["secondary"],"failed gate retained")
 need(r["primary"]["type"]=="Refusal" and r["primary"]["message"]["prefix"]=="snapshot has recorded mismatches" and r["primary"]["message"]["prefix_complete"],"exact primary")
 need(r["phases_entered"]==["TEST","FIX"] and r["phases_completed"]==["TEST"],"phase boundary")
 need(len(r["commands"])==69,"original commands")
 for c in r["commands"]:
  need(c["passed"] and c["returncode"]==0 and c["spawn_attempted"] and c["spawn_returned"],"command exit "+c["name"])
  need(c["stdout_eof"] and c["stderr_eof"] and c["group_absent"] and not c["cleanup"] and not c["errors"],"command lifecycle "+c["name"])
  for stream in ("stdout","stderr"):
   need(pin(z.read(c[stream+"_prefix"]["name"]))==c[stream+"_observed"],"whole stream "+c["name"]+" "+stream)
 phases={c["name"]:c for c in r["commands"] if c["admitted_phase"]}
 need(set(phases)=={"TEST","FIX"},"no FMT admitted")
 for name in phases:need(phases[name]["argv"]==["just",name.lower(),"--locked","-p","codex-hepta-learning-artifacts"],"normal argv")
 snapshots={s["label"]:s for s in r["snapshots"]}
 need(list(snapshots)==["BASE","STAGED","BEFORE_TEST","AFTER_TEST","BEFORE_FIX","AFTER_FIX","FAILURE_AFTER"],"snapshot order")
 extra=["codex-rs/hepta-learning-artifacts/src/owner_publication_capacity.rs","codex-rs/hepta-learning-artifacts/src/owner_publication_history_tests.rs"]
 targets=[c["path"] for c in cfg["changes"]]
 for label,s in snapshots.items():
  need(s["complete"] and s["head_lines"]==snapshots["BASE"]["head_lines"] and s["head_lines"][0]==cfg["base_commit"],"fixed HEAD "+label)
  expected_errors=["unexpected tracked or untracked status entry"]*2+["unexpected source delta"] if label in ("AFTER_FIX","FAILURE_AFTER") else []
  need(s["mismatches"]==expected_errors,"snapshot errors "+label)
  need(len(s["inputs"])==len(cfg["build_inputs"])==24,"build closure "+label)
  for observed,expected in zip(s["inputs"],cfg["build_inputs"]):
   need(observed["path"].endswith("/validation/"+expected["path"]) and observed["pin"]=={"bytes":expected["bytes"],"sha256":expected["sha256"]},"build "+expected["path"])
  need(len(s["targets"])==3,"target closure "+label)
  for observed,expected in zip(s["targets"],cfg["changes"]):
   need(observed["path"].endswith("/validation/"+expected["path"]) and observed["pin"]==expected["before" if label=="BASE" else "after"],"target "+label)
  if label!="BASE":need(s["cached_pin"]==snapshots["STAGED"]["cached_pin"],"fixed staged patch "+label)
  expected_names=[] if label=="BASE" else sorted(targets+(extra if label in ("AFTER_FIX","FAILURE_AFTER") else []))
  need(sorted(s["changed_paths"])==expected_names,"actual delta "+label)
 need(r["control_source_after_complete"] and r["source_after"]==r["source_observations"],"complete fixed control identity")
 need(len(r["source_observations"])==9,"control source closure")
 junit=z.read("NEXTEST_JUNIT.original.xml");need(pin(junit)==r["junit_receipt"]["pin"],"JUnit pin")
 tree=ET.fromstring(junit);cases=tree.findall(".//testcase")
 need(len(cases)==319 and tree.attrib["tests"]=="319","executed cases")
 need(not tree.findall(".//failure") and not tree.findall(".//error") and not tree.findall(".//rerunFailure"),"no failure or retry failure")
 selected=["owner_service_invalid_durable_drain_does_not_acknowledge_or_reopen","evaluated_dispositions_bind_both_actual_manifest_generations","evaluated_dispositions_bind_proposer_and_metric_cell","exact_evaluation_keeps_original_retain_quarantine_and_rollback_path"]
 for name in selected:
  found=[c for c in cases if c.attrib["name"].endswith(name)]
  need(len(found)==1 and not any(x.tag in ("failure","error","skipped","rerunFailure") for x in found[0]),"regression pass "+name)
 plain=re.sub(r"\x1b\[[0-9;]*m","",z.read(phases["TEST"]["stderr_prefix"]["name"]).decode())
 summary=next(s.strip() for s in plain.splitlines() if "319 tests run:" in s)
 need("319 passed, 1 skipped" in summary,"original skip retained")
 diff=z.read("059_AFTER_FIX_UNSTAGED.stdout")
 need(pin(diff)=={"bytes":1662,"sha256":"859afefa71f35986ff798d878ca208e4d83822f603f7611e4e3d54c5dc88f10d"},"full FIX delta")
 need(diff.count(b"diff --git ")==2 and b"+                && !matched.insert(*operation) {" in diff and b"+    let mut different = original;" in diff,"two clippy fixes")
 result={"schema":"hepta.ci-v2.saved-original-review.v1","status":"SAVED_ORIGINAL_VERIFIED","checks":checks,"archive":pin(archive),"members":313,"prefixes":312,"commands":69,"snapshots":list(snapshots),"build_inputs_per_snapshot":24,"original_TEST":{"argv":phases["TEST"]["argv"],"returncode":0,"executed":319,"passed":319,"runner_reported_skipped":1,"junit_cases":319,"summary":summary,"named_regressions":selected},"original_FIX":{"argv":phases["FIX"]["argv"],"returncode":0,"extra_paths":extra,"unstaged_delta":pin(diff)},"original_FMT_entered":False,"gate_status_unchanged":r["status"],"original_target_bytes_unchanged_by_FIX":True,"control_inputs_unchanged":True,"candidate_replays":0,"new_Rust_or_formatter_calls":0}
 with (root/"SAVED_ORIGINAL_REVIEW.json").open("xb") as f:f.write((json.dumps(result,indent=2,sort_keys=True)+"\n").encode())
 print(json.dumps(result,sort_keys=True))
