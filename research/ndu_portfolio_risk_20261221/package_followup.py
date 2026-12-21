import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile


MEMBERS = ("FOLLOWUP_PROTOCOL.md", "followup_pilot.py", "verify_pilot.py", "test_oracle_objective.py")
PARENT_MANIFEST = "fc7a762adba95cf30ae93881296603e20647a3088a40951bc7b287a1271871aa"
PARENT_RESULT = "fcb63965554d266cd2fce11e419b53ea98d53f8c75a2707141e9a323bbe3166d"


def build(output, members=None, runner=None):
    if output.exists():
        raise ValueError("Frozen follow-up source already exists")
    members = MEMBERS if members is None else members
    runner = RUNNER if runner is None else runner
    files = {name: (Path(__file__).parent / name).read_bytes() for name in members}
    manifest = dict(schema=1, parent_manifest_sha256=PARENT_MANIFEST, parent_training_result_sha256=PARENT_RESULT,
        files={name: dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest()) for name, payload in files.items()})
    files["FOLLOWUP_MANIFEST.json"] = json.dumps(manifest, indent=2).encode()
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, payload in files.items():
            entry = zipfile.ZipInfo(name, (2026, 12, 21, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o600 << 16
            archive.writestr(entry, payload)
    payload = stream.getvalue()
    code = runner.replace("PAYLOAD_BASE64", base64.b64encode(payload).decode()).replace(
        "PAYLOAD_SHA256", hashlib.sha256(payload).hexdigest()).replace("PARENT_MANIFEST_SHA256", PARENT_MANIFEST).replace(
        "PARENT_RESULT_SHA256", PARENT_RESULT)
    output.write_text(code)
    output.chmod(0o600)
    manifest.update(source_bytes=len(code.encode()), source_sha256=hashlib.sha256(code.encode()).hexdigest())
    output.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


RUNNER = '''import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import unittest
import zipfile

parser = argparse.ArgumentParser()
parser.add_argument("--prior-root", type=Path, required=True)
parser.add_argument("--output-root", type=Path, required=True)
arguments = parser.parse_args()
prior = arguments.prior_root
output = arguments.output_root
parent_bytes = (prior / "pilot_source" / "INPUT_MANIFEST.json").read_bytes()
if hashlib.sha256(parent_bytes).hexdigest() != "PARENT_MANIFEST_SHA256":
    raise ValueError("Parent manifest identity changed")
if hashlib.sha256((prior / "training" / "RESULT.json").read_bytes()).hexdigest() != "PARENT_RESULT_SHA256":
    raise ValueError("Parent result identity changed")
parent = json.loads(parent_bytes)
captured = {}
for name, record in parent["files"].items():
    if Path(name).name != name:
        raise ValueError("Invalid parent member")
    payload = (prior / "pilot_source" / name).read_bytes()
    if len(payload) != record["bytes"] or hashlib.sha256(payload).hexdigest() != record["sha256"]:
        raise ValueError("Parent input or source changed")
    captured[name] = payload
payload = base64.b64decode("PAYLOAD_BASE64", validate=True)
if hashlib.sha256(payload).hexdigest() != "PAYLOAD_SHA256":
    raise ValueError("Follow-up bundle changed")
with zipfile.ZipFile(io.BytesIO(payload)) as archive:
    for name in archive.namelist():
        if Path(name).name != name or name in captured:
            raise ValueError("Invalid or overlapping follow-up member")
        captured[name] = archive.read(name)
manifest = json.loads(captured["FOLLOWUP_MANIFEST.json"])
for name, record in manifest["files"].items():
    if len(captured[name]) != record["bytes"] or hashlib.sha256(captured[name]).hexdigest() != record["sha256"]:
        raise ValueError("Follow-up source changed")
output.mkdir(exist_ok=False)
source = output / "pilot_source"
source.mkdir()
for name, payload in captured.items():
    (source / name).write_bytes(payload)
(output / "PARENT_MANIFEST.json").write_bytes(parent_bytes)
sys.path.insert(0, str(source.resolve()))
import followup_pilot
from verify_pilot import arrays, verify

suite = unittest.defaultTestLoader.discover(str(source), pattern="test_*objective.py")
qualification = unittest.TextTestRunner(verbosity=2).run(suite)
qualification_record = dict(tests_run=qualification.testsRun, successful=qualification.wasSuccessful(),
                            failures=len(qualification.failures), errors=len(qualification.errors))
(output / "QUALIFICATION.json").write_text(json.dumps(qualification_record, indent=2) + "\\n")
if not qualification.wasSuccessful():
    raise RuntimeError("Qualification failed before follow-up training")
reload_record = verify(source, prior / "training")
(output / "RELOAD_V2.json").write_text(json.dumps(reload_record, indent=2) + "\\n")
result = followup_pilot.run(arrays(source / "data.npz"), arrays(source / "generator.npz"),
                           arrays(source / "actor.npz"), output / "training")
result.update(parent_manifest=parent, followup_manifest=manifest, qualification=qualification_record,
              prior_reload_passed=reload_record["passed"])
(output / "RESULT.json").write_text(json.dumps(result, indent=2) + "\\n")
with tarfile.open(output / "followup_artifacts.tar.gz", "w:gz") as archive:
    archive.add(output / "training", arcname="training")
    for name in ("RESULT.json", "QUALIFICATION.json", "RELOAD_V2.json", "PARENT_MANIFEST.json"):
        archive.add(output / name, arcname=name)
    archive.add(source / "FOLLOWUP_MANIFEST.json", arcname="FOLLOWUP_MANIFEST.json")
print(json.dumps(dict(completed=result["completed"], fits=len(result["fits"]),
                     model_updates=result["completed_model_updates"],
                     critic_only_updates=result["completed_critic_only_updates"])), flush=True)
'''


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    build(parser.parse_args().output)
