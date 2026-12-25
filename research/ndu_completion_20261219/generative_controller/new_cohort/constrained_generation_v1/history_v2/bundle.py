"""Build one bounded, source-bound actor with fixed inputs and no scoring targets."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
originals = {name: (HERE/name).read_text() for name in ("PLAN.json", "INPUTS.json")}
plan, inputs = json.loads(originals["PLAN.json"]), json.loads(originals["INPUTS.json"])
assert inputs["target_content_included"] is False
assert hashlib.sha256(originals["INPUTS.json"].encode()).hexdigest() == plan["baseline_identity"]["input_sha256"]
source = (HERE/"run_cloud.py").read_text()
identities, modules = plan["decoder_module_identities"], {}
for row in identities:
    path = ROOT/row["source_path"]
    raw = path.read_bytes()
    assert path.name == row["name"] and len(raw) == row["bytes"]
    assert hashlib.sha256(raw).hexdigest() == row["sha256"]
    compile(raw, row["name"], "exec")
    modules[row["name"]] = raw.decode("utf-8")
assert len(modules) == len(identities)
digest = hashlib.sha256(source.encode()).hexdigest()
bundle = ("import hashlib,json\n"+
          "SOURCE_ORIGINALS="+repr(originals)+"\n"+
          "PLAN=json.loads(SOURCE_ORIGINALS['PLAN.json'])\n"+
          "INPUTS=json.loads(SOURCE_ORIGINALS['INPUTS.json'])\n"+
          "DECODER_SOURCES="+repr(modules)+"\n"+
          "DECODER_SOURCE_IDENTITIES=json.loads("+repr(json.dumps(identities, sort_keys=True))+")\n"+
          "SOURCE="+repr(source)+"\n"+
          "SOURCE_SHA256="+repr(digest)+"\n"+
          "assert hashlib.sha256(SOURCE.encode()).hexdigest()==SOURCE_SHA256\n"+
          "exec(compile(SOURCE,'frozen_ndu_constrained_cohort.py','exec'))\n")
compile(bundle, "cloud_task.py", "exec")
assert len(bundle.encode()) <= 262144
(HERE/"cloud_task.py").write_text(bundle)
files = []
for name in ("PLAN.json", "INPUTS.json", "run_cloud.py", "bundle.py", "cloud_task.py"):
    raw = (HERE/name).read_bytes()
    files.append({"path": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
(HERE/"SOURCE_MANIFEST.json").write_text(json.dumps({"schema": "hepta.ndu.constrained-actor-source.v1",
    "files": files, "bundled_dependencies": identities}, indent=2, sort_keys=True)+"\n")
print(json.dumps({"source_sha256": digest, "bundle_bytes": len(bundle.encode()),
                  "bundle_sha256": hashlib.sha256(bundle.encode()).hexdigest(), "module_count": len(modules)}))
