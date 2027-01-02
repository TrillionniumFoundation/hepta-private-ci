"""Read-only archive and numeric-state verification; no model import or call."""
from decimal import Decimal, localcontext
import hashlib
import io
import json
from pathlib import Path
import tarfile
import numpy as np

ROOT = Path("/tmp/rsi_effective_clock_readback_26aed_v1")
raw = (ROOT / "originals.tar.xz").read_bytes()
def identity(data):
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest())
assert identity(raw)["sha256"] == "1027c3ff8c0ff5306bfa7b193a9ac6a2a39d2de03d3e2f4f9849c63d5ee050f0"
with tarfile.open(fileobj=io.BytesIO(raw), mode="r:xz") as archive:
    members = archive.getmembers()
    assert len(members) == 39 and len({m.name for m in members}) == 39
    assert all(m.isfile() and not m.name.startswith("/") and ".." not in Path(m.name).parts for m in members)
    data = {m.name: archive.extractfile(m).read() for m in members}
manifest = json.loads(data["ARTIFACTS.json"])
assert len(manifest) == 38
assert {r["path"] for r in manifest} == set(data) - {"ARTIFACTS.json"}
for row in manifest:
    assert identity(data[row["path"]]) == {k: row[k] for k in ("bytes", "sha256", "git_blob")}
decode = lambda path: json.loads(data[path])
source_lock = decode("controls/SOURCE_LOCK.json")
assert identity(data["controls/SOURCE_LOCK.json"])["git_blob"] == "fef13aaa1db0dbd0bcbfa6bede52cff09b791406"
before, after = decode("attempt1/SOURCE_BEFORE.json"), decode("attempt1/SOURCE_AFTER.json")
assert len(before) == 13 and before == after == source_lock["sources"]
for path, item in before.items():
    assert identity(data["source_snapshot/" + path]) == item
control_before = decode("attempt1/CONTROL_BEFORE.json")
assert control_before == decode("attempt1/CONTROL_AFTER.json")
expected_controls = {
    "PROTOCOL.json": "cd77eddfdb4b918828933f77b2598d6dc7ab5c18",
    "SOURCE_LOCK.json": "fef13aaa1db0dbd0bcbfa6bede52cff09b791406",
    "THEORY_ZH.md": "a2a236871130957b7198ceee9cfebb2d6d80ae5a",
    "qualify.py": "a34cbc8b46c4cc4790b6f4d11ea65c340865d18a",
}
assert set(control_before) == set(expected_controls)
for path, blob in expected_controls.items():
    assert identity(data["controls/" + path]) == control_before[path]
    assert control_before[path]["git_blob"] == blob
imported = decode("attempt1/IMPORTED_SOURCE.json")
assert all(path in before and item == before[path] for path, item in imported.items())
result, execution = decode("attempt1/RESULT.json"), decode("EXECUTION.json")
assert result["status"] == "passed"
assert result["step_attempts"] == result["step_returns"] == 4 and result["checks"] == 49
assert result["native_calls"] == result["gpu_calls"] == result["owner_adoptions"] == 0
assert result["sources_unchanged"] and result["controls_unchanged"]
assert execution["exit_code"] == 0 and data["stderr.txt"] == b""
stdout = decode("stdout.txt")
assert all(result[k] == v for k, v in stdout.items())
trace = [json.loads(line) for line in data["attempt1/TRACE.jsonl"].splitlines()]
names = ["tiny_low", "tiny_high", "normal_low", "normal_high"]
assert len(trace) == 8
arrays, cases = {}, []
for index, name in enumerate(names, 1):
    assert trace[2*index-2]["event"] == "step-start" and trace[2*index-1]["event"] == "step-return"
    assert trace[2*index-2]["case"] == trace[2*index-1]["case"] == name
    assert trace[2*index-2]["ordinal"] == trace[2*index-1]["ordinal"] == index
    pair = []
    for suffix in ("input", "output"):
        with np.load(io.BytesIO(data["attempt1/" + name + "." + suffix + ".npz"]), allow_pickle=False) as z:
            pair.append({key: z[key] for key in z.files})
    a, b = pair
    assert a["inputs"].shape == (32,) and not np.any(a["inputs"])
    assert a["memory"].shape == b["memory"].shape == (4, 1)
    assert int(a["cursor"]) == 0 and int(b["cursor"]) == 1
    assert float(a["physical_time"]) == 1.0
    expected = 0.25 if name.endswith("low") else 0.75
    assert np.all(a["memory"] == expected)
    assert np.isfinite(b["outputs"]).all() and b["outputs"].shape == (28,)
    unchanged = a["memory"].tobytes() == b["memory"].tobytes()
    if name.startswith("tiny"):
        assert float(a["elapsed"]) == 2.0**-60
        assert unchanged and a["physical_time"].tobytes() == b["physical_time"].tobytes()
    else:
        assert float(a["elapsed"]) == 1.0 and float(b["physical_time"]) == 2.0
        assert not unchanged
    assert np.array_equal(b["outputs"][4:8], b["features"][4:8])
    assert np.array_equal(b["features"][4:8], 2*(b["memory"][:, 0] - 0.5))
    recorded = result["cases"][index-1]
    assert recorded["case"] == name and recorded["memory_bytes_unchanged"] == unchanged
    assert recorded["after_memory_hex"] == [float(x).hex() for x in b["memory"].flat]
    if name.startswith("tiny"):
        assert float.fromhex(recorded["decay_hex"]) == 1.0
        assert float.fromhex(recorded["gain_hex"]) == 2.0**-60
    arrays[name] = b
    cases.append(dict(case=name, input_keys=sorted(a), output_keys=sorted(b),
                      memory_unchanged=unchanged, output_clock=float(b["physical_time"]),
                      output_memory_hex=[float(x).hex() for x in b["memory"].flat]))
for field in ("boundary", "ready"):
    assert all(np.array_equal(arrays[names[0]][field], arrays[name][field]) for name in names)
with localcontext() as context:
    context.prec = 100
    target = Decimal(-1).exp()/2
    errors = [abs(Decimal.from_float(float(b))-Decimal.from_float(float(a))-target)
              for a, b in zip(arrays["normal_low"]["memory"].flat, arrays["normal_high"]["memory"].flat)]
    assert max(errors) <= Decimal(2)**-50
    assert str(max(errors)) == result["normal_max_decimal_error"]
    error = str(max(errors))
with np.load(io.BytesIO(data["attempt1/AUTHORED_STEM.model.npz"]), allow_pickle=False) as model:
    model_fields = sorted(model.files)
    for key in model.files:
        model[key]
report = dict(schema="hepta.hcsn.effective-clock.archive-readback.v1",
              source_commit="920f44d3e5ac77d29c63ed53e48f48fdbac729b6",
              archive=identity(raw), member_count=39, artifact_identities_verified=38,
              source_identities_verified=13, controls_verified=4, trace_steps=4,
              original_recorded_checks=49, original_execution=execution,
              cases=cases, normal_decimal_error=error, model_npz_fields=model_fields,
              imported_sources_verified=len(imported), source_before_after_equal=True,
              control_before_after_equal=True, audit_model_imports=0, audit_model_calls=0,
              audit_native_calls=0,
              boundary="NPZ arrays and the archived receipts are checked; this does not replay the original experiment.")
text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
(ROOT / "READBACK.json").write_text(text)
print(text)
