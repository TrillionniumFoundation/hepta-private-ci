"""Copy only verified originals into a new canonical-relative delivery; no scorer."""
import hashlib,json,stat
from pathlib import Path,PurePosixPath
HERE=Path(__file__).resolve().parent
Q=Path("/home/qian-qi/hepta-cell-8250-adaptive-ledger-qualification-v1")
W=Path("/home/qian-qi/hepta-cell-8250-adaptive-ledger-source-v1/workspace")
PREFIX="research/cell_biomimetic_20261221/continuation_v2/adaptive_promotion/durable_ledger_v1/"
FREEZE="cd0da69a4773ee024aed18e26c66e0414d4942c3236ad2851afb33a3d0067b80"
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(p):
 s=p.lstat();assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
 return p.read_bytes()
def emit(p,b):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open("xb") as f:f.write(b)
 assert raw(p)==b
def main():
 review=json.loads(raw(HERE/"INDEPENDENT_PACKAGE_REVIEW.json"))
 assert review["status"]=="PASS_INDEPENDENT_ORIGINAL_PACKAGE_REVIEW"
 target=HERE/"publication_payload";target.mkdir(exist_ok=False)
 module=target/PREFIX
 frozen_bytes=raw(W/PREFIX/"SOURCE_FREEZE.json");assert sha(frozen_bytes)==FREEZE
 frozen=json.loads(frozen_bytes)
 source=[e for e in frozen["files"] if e["path"].startswith(PREFIX)]
 assert len(source)==14
 for e in source:
  p=PurePosixPath(e["path"]);assert not p.is_absolute() and ".." not in p.parts
  b=raw(W/p);assert len(b)==e["bytes"] and sha(b)==e["sha256"]
  emit(target/p,b)
 emit(module/"SOURCE_FREEZE.json",frozen_bytes)
 b=raw(W/PREFIX/"REVIEW_STATIC_ZH.md")
 assert sha(b)=="6ccf24cd2efc9647c00c31f0f6386aaadd737e0ab02d51f8d3375108c11dd756"
 emit(module/"REVIEW_STATIC_ZH.md",b)
 emit(module/"RESULT_ZH.md",raw(HERE/"RESULT_ZH.md"))
 pub=json.loads(raw(Q/"PUBLICATION_MANIFEST.json"))
 names={e["path"] for e in pub["files"]}|{"PUBLICATION_MANIFEST.json","CHECKER_PROCESS.json","PENDING_RECOVERY.json","RECOVERED_AND_NEGATIVE.json","PROTOCOL_REFUSALS.json","FINAL_SUCCESS.json","LOST_HISTORY_REFUSAL.json","ALLOCATION_PROCESS.json","LOST_FINALIZATION_PROCESS.json","INTERRUPTED_SCORER.json"}
 for name in sorted(names):
  p=PurePosixPath(name);assert not p.is_absolute() and ".." not in p.parts
  emit(module/"execution_v1"/p,raw(Q/p))
 for name,text in json.loads(raw(HERE/"PARENT_RECEIPTS.json")).items():
  assert Path(name).name==name
  emit(module/"execution_v1"/name,text.encode())
 for name in ("PACKAGE_REVIEW.py","INDEPENDENT_PACKAGE_REVIEW.json","PREPARE_DELIVERY.py"):
  emit(module/"execution_v1"/name,raw(HERE/name))
 rows=[]
 for p in sorted(target.rglob("*")):
  assert not p.is_symlink()
  if p.is_file():
   b=raw(p);assert len(b)<500*1024
   rows.append(dict(path=p.relative_to(target).as_posix(),bytes=len(b),sha256=sha(b)))
 manifest=dict(schema="hepta.adaptive-promotion.delivery.v1",source_freeze_sha256=FREEZE,original_execution_job="1a29a05c29d-d253-54a9",qualification_status="PASS_FINITE_DURABLE_LEDGER_QUALIFICATION",independent_package_review=review["status"],files=rows,preserved_original_dependency_files=30,self_push=False)
 b=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
 emit(HERE/"PUBLICATION_MANIFEST.json",b)
 for e in rows:assert sha(raw(target/e["path"]))==e["sha256"]
 print(json.dumps(dict(payload=str(target),manifest=str(HERE/"PUBLICATION_MANIFEST.json"),manifest_sha256=sha(b),files=len(rows),bytes=sum(e["bytes"] for e in rows),scorer_calls=0,native_calls=0)))
if __name__=="__main__":main()
