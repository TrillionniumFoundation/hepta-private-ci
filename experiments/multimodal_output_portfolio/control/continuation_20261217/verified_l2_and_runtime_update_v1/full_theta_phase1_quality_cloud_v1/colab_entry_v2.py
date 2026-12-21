"""Normal HeptaRuntime private Colab entry for the frozen data-only diagnostic."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import stat
import sys

SOURCE_SHA = "5f46caa6fe41d931d14123fa55c8da405b0927cad9c71c32a405152c7966353d"
INPUT_SHA = "61c4f0bb9d26d136a7223839c9c7f712649f028952a2b2978b9ffea17b456616"

def full_read(path, limit):
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > limit:
        raise ValueError("ordinary bounded single-link file required")
    with path.open("rb") as stream:
        during = os.fstat(stream.fileno())
        raw = stream.read(limit + 1)
        after_fd = os.fstat(stream.fileno())
    after_path = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if len(raw) > limit or not all(getattr(before,k)==getattr(during,k)==getattr(after_fd,k)==getattr(after_path,k) for k in fields):
        raise ValueError("complete unchanged file required")
    return raw

inputs = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
if not inputs.is_absolute() or inputs.resolve() != inputs or inputs.name != "inputs":
    raise ValueError("official flat private input root required")
task = inputs.parent
work = task / "work"
if not work.is_dir() or work.resolve() != work or Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]) != work / "hepta-input-attestation.json":
    raise ValueError("official private task work directory required")
module = inputs / "decompose_quality.py"
input_path = inputs / "INPUT.json"
for path, expected, size in ((module, SOURCE_SHA, 27776), (input_path, INPUT_SHA, 12817)):
    raw = full_read(path, 65536)
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("frozen diagnostic source or INPUT mismatch")

def publish(name, raw):
    if len(raw) > 4 << 20:
        raise ValueError("carrier output exceeds original per-file cap")
    destination = work / name
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    if full_read(destination, 4 << 20) != raw:
        raise ValueError("carrier copy postimage mismatch")
    return {"name":name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def carrier_error(error, stage):
    text = str(error)
    return (json.dumps({"schema":"quality-transport-carrier-error.v1","normal":False,
                       "stage":stage,"error_type":type(error).__name__,
                       "error":text[:4000],"error_text_truncated":len(text)>4000,
                       "diagnostic_failure_original_available":False,
                       "original_science_unchanged":True},
                       sort_keys=True,separators=(",",":"))+"\n").encode()

sys.argv = [str(module), "--input", str(input_path), "--input-sha256", INPUT_SHA]
exit_code = None
run_error = None
try:
    runpy.run_path(str(module), run_name="__main__")
except SystemExit as outcome:
    exit_code = outcome.code if type(outcome.code) is int else 1
    if exit_code != 0:
        run_error = outcome
except Exception as error:
    exit_code, run_error = 1, error
else:
    exit_code, run_error = 1, RuntimeError("diagnostic did not return its explicit terminal")

out = work / "quality_transport_v1"
manifest_raw = None
normal = False
if exit_code == 0:
    try:
        manifest_raw = full_read(out / "MANIFEST.json", 65536)
        output_raw = full_read(out / "RESULT.json", 4 << 20)
        manifest, result = json.loads(manifest_raw), json.loads(output_raw)
        expected_result = {"name":"RESULT.json","bytes":len(output_raw),
                           "sha256":hashlib.sha256(output_raw).hexdigest()}
        if (manifest.get("schema") != "fixed-L2-quality-transport-publication.v1"
            or manifest.get("normal") is not True or manifest.get("publication_complete") is not True
            or manifest.get("input_sha256") != INPUT_SHA or manifest.get("files") != [expected_result]
            or result.get("normal") is not True or result.get("input_sha256") != INPUT_SHA
            or len(result.get("coordinates", [])) != 288):
            raise ValueError("complete normal fixed-menu publication required")
        normal, kind, original_name = True, "diagnostic-result-original", "RESULT.json"
    except Exception as error:
        output_raw = carrier_error(error, "normal-publication-reception")
        kind, original_name, exit_code, manifest_raw = "carrier-error", None, 1, None
else:
    try:
        output_raw = full_read(out / "FAILURE.json", 4 << 20)
        failure = json.loads(output_raw)
        if (failure.get("schema") != "fixed-L2-quality-transport-failure.v1"
            or failure.get("normal") is not False or failure.get("input_sha256") != INPUT_SHA):
            raise ValueError("original diagnostic failure identity mismatch")
        kind, original_name = "diagnostic-failure-original", "FAILURE.json"
    except Exception as error:
        output_raw = carrier_error(run_error or error, "diagnostic-without-complete-failure")
        kind, original_name = "carrier-error", None

output_pin = publish("quality_transport_OUTPUT.json", output_raw)
record = {"schema":"quality-transport-carrier.v2","normal":normal,"output_kind":kind,
          "diagnostic_source_sha256":SOURCE_SHA,"input_sha256":INPUT_SHA,
          "exit_code":exit_code,"output":output_pin,"original_output_name":original_name,
          "original_output_bytes_preserved":original_name is not None,
          "original_normal_manifest_utf8":manifest_raw.decode("utf-8") if manifest_raw is not None else None,
          "original_normal_manifest_sha256":hashlib.sha256(manifest_raw).hexdigest() if manifest_raw is not None else None,
          "scientific_reexecution":False,"profile_or_private_inputs_modified":False}
record_raw = (json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode()
carrier_pin = publish("quality_transport_CARRIER.json", record_raw)
print(json.dumps({"schema":"quality-transport-carrier-publication.v2","normal":normal,
                  "exit_code":exit_code,"artifacts":[output_pin,carrier_pin]},
                 sort_keys=True,separators=(",",":")),flush=True)
raise SystemExit(exit_code)
