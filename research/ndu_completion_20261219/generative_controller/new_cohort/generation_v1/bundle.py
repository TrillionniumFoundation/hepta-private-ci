"""Create the single frozen Python source accepted by hepta-compute."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
source = (HERE/"run_cloud.py").read_text()
plan = json.loads((HERE/"PLAN.json").read_text())
inputs = json.loads((HERE/"INPUTS.json").read_text())
assert inputs["target_content_included"] is False
digest = hashlib.sha256(source.encode()).hexdigest()
bundle = ("import hashlib,json\n"+
          "PLAN=json.loads("+repr(json.dumps(plan,sort_keys=True))+")\n"+
          "INPUTS=json.loads("+repr(json.dumps(inputs,sort_keys=True))+")\n"+
          "SOURCE="+repr(source)+"\n"+
          "SOURCE_SHA256="+repr(digest)+"\n"+
          "assert hashlib.sha256(SOURCE.encode()).hexdigest()==SOURCE_SHA256\n"+
          "exec(compile(SOURCE,'frozen_ndu_text_cohort.py','exec'))\n")
compile(bundle, "cloud_task.py", "exec")
assert len(bundle.encode()) <= 262144
(HERE/"cloud_task.py").write_text(bundle)
files = []
for name in ("PLAN.json","INPUTS.json","run_cloud.py","bundle.py","cloud_task.py"):
    raw=(HERE/name).read_bytes()
    files.append({"path":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
(HERE/"SOURCE_MANIFEST.json").write_text(json.dumps({"files":files},indent=2,sort_keys=True)+"\n")
print(json.dumps({"source_sha256":digest,"bundle_bytes":len(bundle.encode()),
                  "bundle_sha256":hashlib.sha256(bundle.encode()).hexdigest()}))
