"""Package exact frozen sources; this builder performs no cloud operation."""
from pathlib import Path
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
manifest_text = (ROOT / "FROZEN_SOURCE.json").read_text()
manifest = json.loads(manifest_text)
bundle = {p: (ROOT / p).read_text() for p in manifest["files"]}
for path, value in bundle.items():
    assert hashlib.sha256(value.encode()).hexdigest() == manifest["files"][path]["sha256"]
bundle["FROZEN_SOURCE.json"] = manifest_text
payload = json.dumps(bundle)
template = r'''"""Frozen CPU qualification, stable request ce99-theta-retention-portability-20261229-v1."""
from pathlib import Path
import hashlib, json, os, platform, subprocess, sys, time, traceback, zipfile

PAYLOAD = __PAYLOAD__
PAYLOAD_SHA256 = __PAYLOAD_SHA256__
assert hashlib.sha256(PAYLOAD.encode()).hexdigest() == PAYLOAD_SHA256
BUNDLE = json.loads(PAYLOAD)
START = time.monotonic()
ROOT = Path.cwd() / "theta-portability-evidence"
ROOT.mkdir(exist_ok=False)
ARTIFACT = Path.cwd() / "theta-portability-evidence.zip"
SUMMARY = {"schema": "hepta.theta-retention.cloud.v1", "request_id": "ce99-theta-retention-portability-20261229-v1",
           "environments": {}, "all_candidate_qualifications_passed": False,
           "production_gate_unchanged": True, "new_training_or_selection": False,
           "wrapper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
ENV = dict(os.environ)
ENV.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")

def run(label, argv, env, timeout=60):
    begun = time.monotonic()
    remaining = 550-(begun-START)
    if remaining <= 0:
        raise TimeoutError("wrapper's 550-second work deadline exceeded")
    try:
        result = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=min(timeout,remaining))
        code, out, err = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as error:
        code, out, err = 124, error.stdout or "", error.stderr or ""
        if isinstance(out,bytes): out=out.decode(errors="replace")
        if isinstance(err,bytes): err=err.decode(errors="replace")
    (ROOT/(label+".stdout")).write_text(out)
    (ROOT/(label+".stderr")).write_text(err)
    return {"exit_code":code,"elapsed_seconds":time.monotonic()-begun,"stdout":label+".stdout","stderr":label+".stderr"}

try:
    frozen = json.loads(BUNDLE["FROZEN_SOURCE.json"])
    for path, content in BUNDLE.items():
        if path in frozen["files"]:
            assert hashlib.sha256(content.encode()).hexdigest() == frozen["files"][path]["sha256"]
        destination=ROOT/path;destination.parent.mkdir(parents=True,exist_ok=True);destination.write_text(content)
    base=ROOT/"base";candidate=ROOT/"candidate/tools/hcsn/theta_memory_20261229"
    for name in ("existing", "ci-pinned"):
        env=dict(ENV)
        records={};SUMMARY["environments"][name]=records
        if name=="ci-pinned":
            deps=Path.cwd()/"theta-private-ci-deps"
            records["install"]=run(name+"-install",[sys.executable,"-m","pip","install","--disable-pip-version-check","--no-cache-dir","--target",str(deps),"numpy==2.2.6","scipy==1.15.3"],env,240)
            if records["install"]["exit_code"]:
                records["passed"]=False;continue
            env["PYTHONPATH"]=str(deps)
        code="import sys,json,platform,numpy,scipy;print(json.dumps({'python':sys.version,'numpy':numpy.__version__,'scipy':scipy.__version__,'platform':platform.platform()}));numpy.__config__.show()"
        if name=="ci-pinned": code+=";assert numpy.__version__=='2.2.6' and scipy.__version__=='1.15.3'"
        records["versions"]=run(name+"-versions",[sys.executable,"-c",code],env)
        if records["versions"]["exit_code"]:
            records["passed"]=False;continue
        records["baseline"]=run(name+"-baseline",[sys.executable,str(base/"qualify.py"),"--output",str(ROOT/(name+"-baseline.json"))],env)
        records["unit_tests"]=run(name+"-unit-tests",[sys.executable,"-m","unittest","discover","-s",str(candidate),"-p","test_retention_witness.py","-v"],env)
        records["candidate"]=run(name+"-candidate",[sys.executable,str(candidate/"qualify.py"),"--output",str(ROOT/(name+"-candidate.json"))],env)
        old=json.loads((ROOT/(name+"-baseline.json")).read_text())
        new=json.loads((ROOT/(name+"-candidate.json")).read_text())
        assert old["source_sha256"]["qualify.py"]==frozen["files"]["base/qualify.py"]["sha256"]
        assert new["source_sha256"]["qualify.py"]==frozen["files"]["candidate/tools/hcsn/theta_memory_20261229/qualify.py"]["sha256"]
        assert old["source_sha256"]["memory.py"]==new["source_sha256"]["memory.py"]=="e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b"
        records["baseline_checks"]={"checked":old["checked"],"passed":old["passed"],"failed":[v for v in old["checks"] if not v["passed"]]}
        records["candidate_checks"]={"checked":new["checked"],"passed":new["passed"],"legacy_observations":new["legacy_rounding_observations"]}
        records["passed"]=(records["baseline"]["exit_code"] in (0,1) and old["checked"]==42
            and records["unit_tests"]["exit_code"]==0 and "Ran 6 tests" in (ROOT/(name+"-unit-tests.stderr")).read_text()
            and records["candidate"]["exit_code"]==0 and new["checked"]==new["passed"]==45)
    SUMMARY["all_candidate_qualifications_passed"]=(len(SUMMARY["environments"])==2 and all(v.get("passed",False) for v in SUMMARY["environments"].values()))
except Exception:
    SUMMARY["exception"]=traceback.format_exc()
finally:
    SUMMARY["elapsed_seconds"]=time.monotonic()-START
    (ROOT/"SUMMARY.json").write_text(json.dumps(SUMMARY,indent=2)+"\n")
    (ROOT/"executed_wrapper.py").write_bytes(Path(__file__).read_bytes())
    with zipfile.ZipFile(ARTIFACT,"w",zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(ROOT.rglob("*")):
            if path.is_file(): archive.write(path,str(path.relative_to(ROOT)))
    if ARTIFACT.stat().st_size>32*1024*1024: raise RuntimeError("artifact exceeds declared 32 MiB limit")
    print(json.dumps({"artifact":ARTIFACT.name,"artifact_bytes":ARTIFACT.stat().st_size,"artifact_sha256":hashlib.sha256(ARTIFACT.read_bytes()).hexdigest(),"summary":SUMMARY}))
sys.exit(0 if SUMMARY["all_candidate_qualifications_passed"] else 1)
'''
wrapper = template.replace("__PAYLOAD__", repr(payload)).replace("__PAYLOAD_SHA256__", repr(hashlib.sha256(payload.encode()).hexdigest()))
ast.parse(wrapper)
(ROOT / "theta_cloud_wrapper.py").write_text(wrapper)
identity = {"schema":"hepta.theta-retention.wrapper.v1", "wrapper_sha256":hashlib.sha256(wrapper.encode()).hexdigest(),
            "wrapper_bytes":len(wrapper.encode()), "payload_sha256":hashlib.sha256(payload.encode()).hexdigest(),
            "frozen_manifest_sha256":hashlib.sha256(manifest_text.encode()).hexdigest()}
(ROOT / "WRAPPER_IDENTITY.json").write_text(json.dumps(identity,indent=2)+"\n")
print(json.dumps(identity))
