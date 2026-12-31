import hashlib,json
from pathlib import Path
C=Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229")
A=C/"execution/initial_state_gradient_actual_rog_v1"
O=C/"initial_state_gradient_publication_preparation_v1"
O.mkdir(exist_ok=True)
def ident(p):
 b=p.read_bytes()
 return {"path":str(p),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"lines":len(b.splitlines())}
roots=[A/"public_review",C/"initial_state_gradient_transport_source_v1",C/"initial_state_content_qualification_source_v1",C/"root_initial_gradient_transport_review_v1",C/"root_initial_content_source_review_v1",A/"postrun_review_v1",C/"execution/initial_state_gradient_cgroup_observation_v1",C/"execution/initial_state_gradient_preflight_v1"]
data={"schema":"hepta.initial54-publication-inventory.v1","public":{},"review_directories":{}}
for p in roots:
 assert p.is_dir(),str(p)
 data["public"][str(p)]=[ident(f) for f in sorted(p.rglob("*")) if f.is_file() and not f.is_symlink()]
for p in (C/"general_solver_reviews_v1").iterdir():
 if p.is_dir() and ("initial" in p.name or "state" in p.name):
  data["review_directories"][str(p)]=[ident(f) for f in sorted(p.rglob("*")) if f.is_file() and not f.is_symlink()]
data["actual_root_files"]=[ident(f) for f in sorted(A.iterdir()) if f.is_file()]
cloud=C/"execution/initial_state_gradient_cloud_environment_v1"
data["cloud_safe"]=[ident(p) for p in [cloud/"observed_public/INITIAL_ENVIRONMENT.json",cloud/"observed_public/ENVIRONMENT_COMPATIBILITY_V1.json",cloud/"observed_public/PUBLIC_LIFECYCLE_V1.json"]]
out=O/"SOURCE_INVENTORY_V2.json";blob=(json.dumps(data,sort_keys=True,indent=2)+"\n").encode();out.write_bytes(blob)
print(json.dumps({"inventory":ident(out),"counts":{k:len(v) for k,v in data["public"].items()},"reviews":data["review_directories"],"public_paths":[p["path"] for p in data["public"][str(A/"public_review")]],"cloud_safe":data["cloud_safe"],"actual_root_files":data["actual_root_files"]},sort_keys=True))
