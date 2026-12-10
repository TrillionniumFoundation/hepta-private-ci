"""Package source bytes and preregistration; do not import or execute any model."""

import ast
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
manifest = json.loads((ROOT / "SOURCE_MANIFEST.json").read_text())
protocol = json.loads((ROOT / "feedback_protocol.json").read_text())
names = {"run.py":"owner_run.py", "common.py":"owner_common.py", "child.py":"owner_child.py", "meta_fit.py":"meta_fit.py"}
bundle = {}
for name, reference in names.items():
    raw = (ROOT / "reference" / reference).read_bytes()
    row = next(row for row in manifest["files"] if row["copy_path"] == "reference/"+reference)
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("reference source changed")
    ast.parse(raw.decode())
    bundle[name] = dict(base64=base64.b64encode(raw).decode(), sha256=row["sha256"], git_blob=row["git_blob"], source_path=row["source_path"], source_ref=manifest["git_ref"])
body = (ROOT / "feedback_budget_body.py").read_text()
job = ("# Frozen bounded preflight; original source bytes are embedded below.\nSOURCE_BUNDLE = " + repr(bundle) + "\nPROTOCOL = " + repr(protocol) + "\n" + body).encode()
ast.parse(job.decode())
job_path = ROOT / "feedback_budget_job.py"
job_path.write_bytes(job)
job_hash = hashlib.sha256(job).hexdigest()
launcher_body = (ROOT / "feedback_launcher_body.py").read_text()
launcher = ("JOB_SHA256 = " + repr(job_hash) + "\nJOB_BASE64 = " + repr(base64.b64encode(job).decode()) + "\n" + launcher_body).encode()
ast.parse(launcher.decode())
launcher_path = ROOT / "feedback_budget_launcher.py"
launcher_path.write_bytes(launcher)
result = dict(schema="hepta.feedback-preflight-build.v1", local_model_executions=0, local_native_owner_operations=0,
    validation="AST parsing, frozen protocol and exact-source SHA matching only",
    source_ref=manifest["git_ref"], source_manifest_sha256=hashlib.sha256((ROOT / "SOURCE_MANIFEST.json").read_bytes()).hexdigest(),
    protocol_sha256=hashlib.sha256((ROOT / "feedback_protocol.json").read_bytes()).hexdigest(),
    body_sha256=hashlib.sha256(body.encode()).hexdigest(),
    job=dict(path=job_path.name, sha256=job_hash, bytes=len(job)),
    launcher=dict(path=launcher_path.name, sha256=hashlib.sha256(launcher).hexdigest(), bytes=len(launcher)),
    launch_command="python feedback_budget_launcher.py", expected_artifact="feedback_budget_evidence.tar.gz")
(ROOT / "FEEDBACK_BUILD.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
print(json.dumps(result, sort_keys=True))
