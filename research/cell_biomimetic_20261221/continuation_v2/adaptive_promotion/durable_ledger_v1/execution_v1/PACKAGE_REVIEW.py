"""Read-only original archive/source/SQLite review; no ledger or scorer imports."""
from collections import Counter
from fractions import Fraction
import hashlib,json,sqlite3,stat,tarfile
from pathlib import Path,PurePosixPath
from urllib.parse import quote
HERE=Path(__file__).resolve().parent
Q=Path("/home/qian-qi/hepta-cell-8250-adaptive-ledger-qualification-v1")
W=Path("/home/qian-qi/hepta-cell-8250-adaptive-ledger-source-v1/workspace")
PREFIX="research/cell_biomimetic_20261221/continuation_v2/adaptive_promotion/durable_ledger_v1/"
FREEZE="cd0da69a4773ee024aed18e26c66e0414d4942c3236ad2851afb33a3d0067b80"
ARCHIVE="ae5b55e9affb9015d5a89c4ffc61f72c6dbbc85cfe6a3a150462357ad3567cb9"
PUB="a86bbce06b06df7bd643dc7d6f155e4621e809e507edb982a005557be86e9fd9"
def sha(b):return hashlib.sha256(b).hexdigest()
def raw(p):
 s=p.lstat()
 assert stat.S_ISREG(s.st_mode) and s.st_nlink==1
 return p.read_bytes()
def rel(s):
 p=PurePosixPath(s)
 assert not p.is_absolute() and str(p)==s and p.parts and ".." not in p.parts and "\\" not in s
 return p
def read(p):return json.loads(raw(p))
def main():
 protected={}
 def protect(p,h=None):
  b=raw(p)
  if h:assert sha(b)==h
  protected[str(p)]=sha(b)
  return b
 pub=json.loads(protect(Q/"PUBLICATION_MANIFEST.json",PUB))
 for e in pub["files"]:
  b=protect(Q/rel(e["path"]),e["sha256"]);assert len(b)==e["bytes"]<500*1024
 assert len(protect(Q/"EVIDENCE.tar.xz",ARCHIVE))==137556
 m=json.loads(protect(Q/"MANIFEST.json"))
 expected={e["path"]:e for e in m["files"]}
 assert len(expected)==len(m["files"])==305
 b=raw(Q/"MANIFEST.json")
 expected["MANIFEST.json"]=dict(path="MANIFEST.json",bytes=len(b),sha256=sha(b))
 archived={}
 with tarfile.open(Q/"EVIDENCE.tar.xz","r:xz") as t:
  for member in t:
   rel(member.name);assert member.isfile() and member.name not in archived and member.name in expected
   b=t.extractfile(member).read();e=expected[member.name]
   assert member.size==len(b)==e["bytes"] and sha(b)==e["sha256"]
   assert b==protect(Q/member.name,e["sha256"])
   archived[member.name]=b
 assert set(archived)==set(expected) and len(archived)==306
 f=json.loads(protect(W/PREFIX/"SOURCE_FREEZE.json",FREEZE))
 assert len(f["files"])==44 and sha(archived["inputs/SOURCE_FREEZE.json"])==FREEZE
 for e in f["files"]:
  b=protect(W/rel(e["path"]),e["sha256"])
  assert len(b)==e["bytes"] and archived["inputs/workspace/"+e["path"]]==b
 protect(W/PREFIX/"REVIEW_STATIC_ZH.md","6ccf24cd2efc9647c00c31f0f6386aaadd737e0ab02d51f8d3375108c11dd756")
 result=read(Q/"RESULT.json");ps=read(Q/"PROCESS_RESULTS.json")
 p=ps["processes"]
 assert [x["returncode"] for x in p]==[71,72,0,79,0,0,0,0,0]
 assert len({x["pid"] for x in p})==9 and all(not x["timed_out"] for x in p)
 dbpath=Q/"ledger/owner.sqlite";original=protect(dbpath)
 for suffix in ("-wal","-journal"):
  side=Path(str(dbpath)+suffix);assert not side.exists() or side.stat().st_size==0
 db=sqlite3.connect("file:"+quote(str(dbpath),safe="/")+"?mode=ro&immutable=1",uri=True);db.row_factory=sqlite3.Row
 assert db.execute("SELECT next_j FROM promotion_campaign").fetchone()[0]==9
 a=list(db.execute("SELECT * FROM promotion_attempts ORDER BY j"))
 assert [r["j"] for r in a]==list(range(1,9))
 assert [r["state"] for r in a]==["FINAL","FINAL","REJECTED","REJECTED","REJECTED","REJECTED","ABANDONED","FINAL"]
 calls=list(db.execute("SELECT * FROM promotion_calls"))
 assert Counter(r["phase"] for r in calls)=={"RETURNED":196,"STARTED":1}
 assert db.execute("SELECT count(*) FROM promotion_events WHERE kind='ARM_STARTED'").fetchone()[0]==197
 assert sum(n.startswith("scorer_entries/") for n in archived)==197
 ids=dict(db.execute("SELECT kind,count(*) FROM promotion_seen GROUP BY kind"))
 assert ids=={"batch":8,"receipt":223,"unit":223}
 alpha=sum((Fraction(int(x[0]),int(x[1])) for r in a for x in json.loads(r["reservation"])["alphas"]),Fraction())
 assert alpha==Fraction(2,45)
 intents=list(db.execute("SELECT * FROM intents"))
 assert Counter(r["status"] for r in intents)=={"committed":3,"pending":1}
 owners={json.loads(r["payload"])["j"]:r for r in intents}
 assert owners[7]["receipt"] is None and owners[7]["reserved"]==257
 verdicts={str(j):json.loads(owners[j]["receipt"])["output"]["verdict"] for j in (1,2,8)}
 assert verdicts=={"1":"RULE_PASS","2":"RULE_HOLD","8":"RULE_PASS"}
 assert sum(json.loads(owners[j]["receipt"])["work_units"] for j in (1,2,8))==195
 unknown=[r for r in calls if r["phase"]=="STARTED"]
 assert len(unknown)==1 and unknown[0]["j"]==7 and unknown[0]["ordinal"]==2
 assert all(unknown[0][k] is None for k in ("raw","finish_event","elapsed_ns","work_units"))
 assert sum(r["work_units"] for r in calls if r["work_units"] is not None)==196
 db.close();assert raw(dbpath)==original
 for path,h in protected.items():assert sha(raw(Path(path)))==h
 cpu={k:sum(x.get("child_cpu",{}).get(k,0) for x in p)+sum(g["aggregate_child_cpu"][k] for g in ps["concurrent_cost_groups"]) for k in ("user_seconds","system_seconds")}
 out=dict(status="PASS_INDEPENDENT_ORIGINAL_PACKAGE_REVIEW",archive_sha256=ARCHIVE,archive_bytes=137556,archive_members=306,source_freeze_sha256=FREEZE,source_files=44,unchanged_original_files=len(protected),database_sha256=sha(original),original_pids=[x["pid"] for x in p],original_returncodes=[x["returncode"] for x in p],original_scorer_entries=197,original_scorer_returns=196,original_unknown_returns=1,original_unique_ids=ids,original_verdicts=verdicts,allocated_alpha=["2","45"],next_j=9,original_settled_owner_work=195,original_partial_known_arm_work=4,original_total_known_arm_work=196,fixture_span_wall_ns=max(x["end_wall_ns"] for x in p)-min(x["start_wall_ns"] for x in p),fixture_children_cpu=cpu,current_review_sqlite_connections=1,current_review_scorer_calls=0,current_review_native_calls=0,current_review_training_calls=0,original_source_and_evidence_unchanged=True)
 with (HERE/"INDEPENDENT_PACKAGE_REVIEW.json").open("x") as out_file:json.dump(out,out_file,sort_keys=True,indent=2);out_file.write("\n")
 print(json.dumps(out,sort_keys=True))
if __name__=="__main__":main()
