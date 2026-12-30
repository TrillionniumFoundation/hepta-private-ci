import hashlib,json,pathlib,sys,ast
p=json.load(sys.stdin);S=pathlib.Path(p["source"]);O=pathlib.Path(p["prepare"]);D=pathlib.Path(p["snapshot"]);P=p["prefix"]
O.mkdir(mode=0o700,exist_ok=False)
def ident(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest(),"lines":len(b.splitlines())}
def read(path):
 assert path.is_file() and not path.is_symlink() and path.stat().st_nlink==1 and path.stat().st_size<=1048576,str(path)
 return path.read_bytes()
def write(path,b):
 path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
 with path.open("xb") as f:f.write(b)
 assert read(path)==b
def jb(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()
freeze=read(S/"SOURCE_FREEZE_V2.json")
assert ident(freeze)["sha256"]=="7fb03dc8095c3354bbcbe0d13084747745c25b183df1833611945adbde6ef764"
q=json.loads(freeze);assert q["status"]=="REVIEWED_SOURCE_ONLY" and q["scientific_runs"]==0
secret_keys={"launch_nonce","lease_key","api_key","access_token","refresh_token","password","session_id","credential_secret","authorization"}
def scan(x,path):
 if isinstance(x,dict):
  for k,v in x.items():
   if k.lower() in secret_keys:assert v in (None,False,""),path+"."+k
   scan(v,path+"."+k)
 elif isinstance(x,list):
  for i,v in enumerate(x):scan(v,path+"."+str(i))
groups=[
 {"name":"01_conditional_and_limit","message":"research: document conditional NDU and continuous risk limit","members":["CONDITIONAL_NDU_OPERATOR_V1_ZH.md","CONTINUOUS_LIMIT_AND_RESET_V1_ZH.md"]},
 {"name":"02_portfolio_and_error","message":"research: specify local allocation and policy error bounds","members":["LOCAL_MERTON_OUTPUT_PORTFOLIO_V1_ZH.md","MODEL_ERROR_AND_POLICY_REGRET_V1_ZH.md"]},
 {"name":"03_retained_history","message":"research: retain conditional control corrections and original drafts","members":[r["path"] for r in q["files"] if r["path"].startswith("source_history/") or r["path"].endswith(".patch")]},
 {"name":"04_primary_review","message":"research: preserve independent domain and model error reviews","members":["independent_review/INDEPENDENT_REVIEW_V1.json","independent_review/DOMAIN_AND_ACTIVATION_ADDENDUM_V1_ZH.md","independent_review/MODEL_ERROR_INDEPENDENT_REVIEW_V1.json"]},
 {"name":"05_review_addenda","message":"research: preserve critic and portfolio review addenda","members":["independent_review/PORTFOLIO_V2_DELTA_REVIEW_V1.json","independent_review/CRITIC_DOMAIN_ADDENDUM_V1_ZH.md","independent_review/SOURCE_IDENTITY_REVIEW_V1.json"]},
 {"name":"06_observed_contract","message":"research: bind observed HIA contract and source only scope","members":["hia_contract_snapshot/MANIFEST_RAW.json","hia_contract_snapshot/OBSERVATION.json","hia_contract_snapshot/HIA_NDU_INTERFACE_ZH.md","README_ZH.md","SOURCE_FREEZE_V2.json","publication_preparation/BUILD_PUBLICATION_V1.py"]}
]
mapping={n:g["name"] for g in groups for n in g["members"]}
assert len(mapping)==len(q["files"])+2
rows=[]
for r in q["files"]:
 name=r["path"];assert not pathlib.PurePosixPath(name).is_absolute() and ".." not in pathlib.PurePosixPath(name).parts
 data=read(S/name);v=ident(data);assert v["bytes"]==r["bytes"] and v["sha256"]==r["sha256"],name
 if name.endswith(".json"):scan(json.loads(data),name)
 hand=v["lines"] if name.endswith(".md") or r["kind"]=="review" and name.endswith(".json") else 0
 rows.append(dict(relative_path=P+"/"+name,source_path=str(S/name),original_path=str(S/name),group=mapping[name],kind=r["kind"],publication_precondition="absent",handwritten_lines=hand,**v))
write(O/"BUILD_PUBLICATION_V1.py",p["builder"].encode());ast.parse(p["builder"])
for name,path in [("SOURCE_FREEZE_V2.json",S/"SOURCE_FREEZE_V2.json"),("publication_preparation/BUILD_PUBLICATION_V1.py",O/"BUILD_PUBLICATION_V1.py")]:
 data=read(path);v=ident(data);rows.append(dict(relative_path=P+"/"+name,source_path=str(path),original_path=str(path),group=mapping[name],publication_precondition="absent",handwritten_lines=v["lines"] if name.endswith(".py") else 0,**v))
for g in groups:
 g["files"]=[P+"/"+n for n in g.pop("members")];g["handwritten_lines"]=sum(r["handwritten_lines"] for r in rows if r["group"]==g["name"]);assert g["handwritten_lines"]<=500,g["name"]
assert {r["relative_path"] for r in rows}=={n for g in groups for n in g["files"]}
D.mkdir(mode=0o700,exist_ok=False)
for r in rows:write(D/r["relative_path"],read(pathlib.Path(r["source_path"])))
name=P+"/PUBLICATION_MANIFEST_V2.json"
manifest={"schema":"hepta.publication-manifest.v1","stage":"continuous_ndu_portfolio_v2","status":"REVIEWED_SOURCE_ONLY","source_directory":str(D),"destination_directory":"","canonical_prefix":P,"files":rows,"file_count":len(rows),"total_bytes":sum(r["bytes"] for r in rows),"groups":groups,"manifest_self_group":groups[-1]["name"],"expected_existing_git_blobs":{},"all_paths_are_new":True,"scientific_runs":0,"new_model_native_training_or_numeric_execution":False,"original_failure_counterexamples_and_drafts_retained":True,"frozen_source":{"path":str(S/"SOURCE_FREEZE_V2.json"),**ident(freeze)},"private_payload_paths":[],"scope":"Conditional mathematical results and current service contract. No new model, optimizer, sampler, ODE, native or training execution; assumptions and unresolved conditions remain explicit."}
m=jb(manifest);write(D/name,m)
assert {str(x.relative_to(D)) for x in D.rglob("*") if x.is_file()}=={r["relative_path"] for r in rows}|{name}
config={"name":"continuous-ndu-portfolio-theory-reviewed-v2","source_directory":str(D),"destination_directory":"","approved_base":p["approved_base"],"manifest_name":name,"manifest_sha256":ident(m)["sha256"],"file_count":len(rows)+1,"allow_existing_directory":True,"expected_existing_git_blobs":{},"groups":[{"group":g["name"],"message":g["message"]} for g in groups]}
write(O/"PUBLISHER_CONFIG_V2.json",jb(config))
receipt={"passed":True,"source_only":True,"frozen_original_files":len(q["files"]),"frozen_original_bytes":sum(r["bytes"] for r in q["files"]),"publication_files":len(rows)+1,"manifest":dict(path=str(D/name),**ident(m)),"source_freeze":dict(path=str(S/"SOURCE_FREEZE_V2.json"),**ident(freeze)),"readme":dict(path=str(D/P/"README_ZH.md"),**ident(read(D/P/"README_ZH.md"))),"groups":[{"name":g["name"],"files":len(g["files"]),"handwritten_lines":g["handwritten_lines"]} for g in groups],"no_scientific_execution":True,"all_original_source_identity_checks_passed":True,"source_snapshot_bytes_exact":True,"sensitive_json_field_matches":0}
write(O/"PREPARE_RECEIPT_V1.json",jb(receipt));print(json.dumps(receipt,sort_keys=True))
