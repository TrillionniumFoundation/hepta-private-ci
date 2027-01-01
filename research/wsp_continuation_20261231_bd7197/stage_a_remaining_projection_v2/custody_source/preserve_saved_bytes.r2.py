"""Byte-only custody of an already completed StageA remaining-projection run.
No task import, Fraction evaluation, projection, model, solver or RNG."""
from pathlib import Path, PurePosixPath
import hashlib, json, os, stat, zipfile
RUN="wsp-bd719729-stage-a-remaining-projection-once-v2"
ROOT=Path("/dev/shm/bd719729_wsp/stage_a_remaining_projection_actual_v2")
SRC=Path("/dev/shm/bd719729_wsp/stage_a_remaining_projection_v2")
OUT=Path("/dev/shm/bd719729_wsp/stage_a_remaining_projection_custody_v2")
NAME="STAGE_A_REMAINING_PROJECTION_COMPLETE.private.zip"
EXPECTED={"bytes":1865085,"sha256":"e2805adc1e512aa9b2bec983da389d178b4da38c72ea7294ccc626924f304dce"}
FREEZE="72d588c5477b8360eaef320a0ce327c39db41823047d39a08ecf480794fb76e1"
def desc(b):
 return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def read(p,limit=4<<20):
 s=p.lstat()
 assert stat.S_ISREG(s.st_mode) and not p.is_symlink() and s.st_nlink==1 and s.st_size<=limit
 b=p.read_bytes();assert len(b)==s.st_size
 return b
def dump(x):
 return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
def write(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
 assert read(p,8<<20)==b
def parse(b):
 def pairs(items):
  out={}
  for k,v in items:
   assert k not in out;out[k]=v
  return out
 return json.loads(b,object_pairs_hook=pairs)
def main():
 archive=read(ROOT/NAME);assert desc(archive)==EXPECTED
 with zipfile.ZipFile(ROOT/NAME) as z:
  infos=z.infolist();names=[x.filename for x in infos]
  assert len(names)==32 and len(set(names))==32 and z.testzip() is None
  for x in infos:
   p=PurePosixPath(x.filename)
   assert not p.is_absolute() and ".." not in p.parts and not x.is_dir() and x.file_size<=2<<20
  data={n:z.read(n) for n in names}
 manifest=parse(data["COMPLETE_MANIFEST.private.json"])
 assert manifest["execution_id"]==RUN and manifest["manifest_excludes_itself"] is True
 assert set(data)=={r["path"] for r in manifest["files"]}|{"COMPLETE_MANIFEST.private.json"}
 for r in manifest["files"]:assert desc(data[r["path"]])=={k:r[k] for k in ("bytes","sha256")}
 fr=data["binding/SOURCE_FREEZE.json"];assert desc(fr)["sha256"]==FREEZE and fr==read(SRC/"SOURCE_FREEZE.json")
 freeze=parse(fr)
 assert len(freeze["files"])==16
 for path,r in freeze["files"].items():
  b=data["frozen/"+path]
  assert b==read(SRC/path) and desc(b)=={k:r[k] for k in ("bytes","sha256")}
 for n in data:
  if n.startswith("actual/"):assert data[n]==read(ROOT/"actual_once"/n.removeprefix("actual/"))
 originals={n:read(ROOT/n) for n in ("EXTERNAL_OBSERVATION.json","EXTERNAL_OWNER.json","INTERNAL_TERMINAL.private.json","ROOT_ADMISSION.private.json","RUN_CONFIG.private.json","SOURCE_REVIEW.json","stdout.original.log","stderr.original.log")}
 config=parse(originals["RUN_CONFIG.private.json"]);review=parse(originals["SOURCE_REVIEW.json"]);admit=parse(originals["ROOT_ADMISSION.private.json"])
 assert config["execution_id"]==RUN and config["source_freeze_sha256"]==FREEZE
 assert desc(originals["SOURCE_REVIEW.json"])["sha256"]==config["review_sha256"]==admit["source_review_sha256"]
 assert review["review_pass"] is True and review["source_freeze_sha256"]==admit["source_freeze_sha256"]==FREEZE
 assert admit["remaining_projection_admitted"] is True and admit["automatic_retry"] is False
 for n in ("RUN_CONFIG.private.json","SOURCE_REVIEW.json","ROOT_ADMISSION.private.json"):
  assert data["binding/"+n]==originals[n]
 external=parse(originals["EXTERNAL_OBSERVATION.json"]);term=parse(originals["INTERNAL_TERMINAL.private.json"]);result=parse(data["actual/RESULT.private.json"])
 assert external["execution_id"]==RUN and external["external_completion_observed"] is True
 assert external["terminal_call"]["result"]["exit_code"]==0 and external["not_inferred_from_internal_terminal"] is True
 assert term["intended_exit_code"]==0 and term["error"] is None and term["package"]["archive"]==EXPECTED and term["package"]["members"]==32
 assert result["execution_id"]==RUN and result["continuous_projection_checked_both"] is True
 assert result["new_actual_projection_calls_completed"]==2 and result["cumulative_actual_projection_calls_completed"]==3 and result["prior_execution_remains_failed"] is True
 projections={}
 for rep in ("HCSN","EWMA"):
  b=data["actual/PROJECTION_"+rep+".private.json"];x=parse(b);a=x["answer"];ind=x["independent"]
  assert a["status"]=="CONTINUOUS_LEXICOGRAPHIC_POINT" and len(a["original_excesses"])==370
  assert a["alpha"]==a["alpha_interval"][0] and a["alpha_interval"][1]=={"numerator":"1","denominator":"1"}
  assert ind["all_original_rows_feasible"] is True and ind["lexicographic_minimum_proved"] is True
  assert x["original_alpha_zero_infeasible_not_full_family"] is True and x["original_anchor_feasible"] is True
  assert x["actual_weight_materializations"]==x["actual_F32_rounding_calls"]==x["actual_model_calls"]==x["actual_consumer_calls"]==0
  active=ind["all_active_constraints"]
  assert len(active)==2 and all(r["original_role"]=="selected_static_truth" and r["is_original_wrong_sign_protection"] is False for r in active)
  assert {r["name"] for r in active}==set(ind["alpha_dual"]["weights"])
  projections[rep]={"original_report":desc(b),"saved_alpha_min_exact":a["alpha"],"saved_alpha_upper_exact":a["alpha_interval"][1],"saved_all_original_rows_feasible":ind["all_original_rows_feasible"],"saved_lexicographic_minimum_proved":ind["lexicographic_minimum_proved"],"active_constraint_count":len(active),"active_roles":["selected_static_truth"],"active_wrong_sign_protection":False,"actual_F32_rounding_calls":0,"weight_materialization_calls":0,"source_of_numeric_values":"Original saved report; no arithmetic recomputation in this custody review"}
 public={"schema":"hepta.stage-a-remaining-projection.saved-byte-custody-review.v2","execution_id":RUN,"byte_custody_review_pass":True,"independent_projection_recalculation_performed":False,"source_freeze_sha256":FREEZE,"original_archive":EXPECTED,"archive_members_crc_sha_verified":32,"manifest_leaves_verified":31,"frozen_member_bytes_verified":16,"frozen_source_matches_actual_config_and_review":True,"external_exit_code":0,"external_observation":desc(originals["EXTERNAL_OBSERVATION.json"]),"external_observation_provenance":external["origin"],"external_completion_not_inferred_from_internal_terminal":True,"raw_stdout":desc(originals["stdout.original.log"]),"raw_stderr":desc(originals["stderr.original.log"]),"internal_terminal":desc(originals["INTERNAL_TERMINAL.private.json"]),"original_result":desc(data["actual/RESULT.private.json"]),"reported_counts":result["counts"],"new_projection_calls_saved":2,"cumulative_projection_calls_saved":3,"prior_v1_remains_failed":True,"prior_HCSN_missing_point_not_reconstructed":True,"original_stage_a_chain_exit3_preserved":True,"original_42_fixtures_and_740_708_audit_not_rerun":True,"projections":projections,"not_claimed":["New numerical proof independent of the original saved checks","F32 realizability or accepted physical edit","Complete family infeasibility","Quality or financial NDU gain","Current host/provider observation"],"custody_activity":{"task_imports":0,"Fraction_calls":0,"projection_or_solver_calls":0,"model_score_filter_RNG_calls":0,"H_processes":0,"Git_ref_changes":0}}
 OUT.mkdir(parents=True,exist_ok=False)
 write(OUT/"original"/NAME,archive)
 for n,b in originals.items():write(OUT/"outer"/n,b)
 public["custody_metadata_history"]={"first_attempt_exit":1,"first_attempt_error":"TypeError: source-freeze files is a mapping, not a list of descriptors","first_attempt_before_output_directory_creation":True,"original_scientific_run_unchanged":True,"task_numeric_reexecution":0,"r2_change":"Iterate exact mapping items; all SHA checks unchanged"}
 write(OUT/"SAVED_BYTE_CUSTODY_REVIEW.public.json",dump(public))
 files=[{"path":p.relative_to(OUT).as_posix(),**desc(read(p,8<<20))} for p in sorted(OUT.rglob("*")) if p.is_file()]
 write(OUT/"CUSTODY_MANIFEST.private.json",dump({"schema":"hepta.stage-a-remaining-projection.custody-manifest.v2","execution_id":RUN,"files":files,"manifest_excludes_itself":True,"no_original_bytes_changed":True}))
 bundle=OUT.parent/"STAGE_A_REMAINING_PROJECTION_CUSTODY.private.zip"
 with bundle.open("xb") as out:
  with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
   for p in sorted(OUT.rglob("*")):
    if p.is_file():
     i=zipfile.ZipInfo(p.relative_to(OUT).as_posix(),(2027,1,1,0,0,0));i.create_system=3;i.external_attr=0o100600<<16;z.writestr(i,read(p,8<<20))
  out.flush();os.fsync(out.fileno())
 with zipfile.ZipFile(bundle) as z:
  assert z.testzip() is None
  for n in z.namelist():assert z.read(n)==read(OUT/n,8<<20)
 assert read(ROOT/NAME)==archive
 print(json.dumps({"complete_private_bundle":str(bundle),**desc(read(bundle,8<<20)),"public_review":str(OUT/"SAVED_BYTE_CUSTODY_REVIEW.public.json"),"public_review_identity":desc(read(OUT/"SAVED_BYTE_CUSTODY_REVIEW.public.json")),"byte_custody_pass":True,"numerical_reexecution":0}))
if __name__=="__main__":main()
