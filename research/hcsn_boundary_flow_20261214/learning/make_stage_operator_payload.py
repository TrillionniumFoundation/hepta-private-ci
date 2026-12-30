"""Freeze the known-field, observed-stage identification task for HeptaRuntime."""

import base64
import hashlib
import json
from pathlib import Path
import zlib


ROOT = Path(__file__).resolve().parents[1]


def main():
    protocol_path = ROOT / "learning/stage_operator_protocol_v1.json"
    protocol = json.loads(protocol_path.read_text())
    files = {}
    for name in list(protocol["source_sha256"]) + ["learning/stage_operator_protocol_v1.json"]:
        raw = (ROOT / name).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if name in protocol["source_sha256"] and digest != protocol["source_sha256"][name]:
            raise ValueError("frozen source changed: " + name)
        files[name] = {"sha256": digest, "base64": base64.b64encode(raw).decode()}
    manifest = {"schema": "hcsn-stage-operator-payload-manifest-v1",
                "files_sha256": {name: value["sha256"] for name, value in files.items()},
                "protocol_sha256": hashlib.sha256(protocol_path.read_bytes()).hexdigest(),
                "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    data = {"manifest": manifest, "files": files}
    encoded = base64.b64encode(zlib.compress(json.dumps(data, sort_keys=True,
                                                    separators=(",", ":")).encode(), 9)).decode()
    script = '''"""Frozen conditional operator identification; create-only output."""
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
import base64
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sys
import time
import zlib
sys.dont_write_bytecode = True
started = time.perf_counter()
DATA = """PAYLOAD_DATA"""
archive = json.loads(zlib.decompress(base64.b64decode(DATA)))
root = Path.cwd() / "hcsn_stage_operator_v1"
root.mkdir(exist_ok=False)
inputs = root / "inputs"
inputs.mkdir()
for relative, entry in archive["files"].items():
    path = inputs / relative
    if Path(relative).is_absolute() or ".." in Path(relative).parts:
        raise ValueError("relative frozen paths required")
    raw = base64.b64decode(entry["base64"])
    if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError("frozen input SHA mismatch")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)
with (root / "payload_manifest.json").open("x") as stream:
    stream.write(json.dumps(archive["manifest"], indent=2) + "\\n")
sys.path.insert(0, str(inputs / "learning"))
sys.argv = [str(inputs / "learning/stage_operator_probe.py"), "--output-dir", str(root / "results")]
runpy.run_path(sys.argv[0], run_name="__main__")
shutil.make_archive(str(root / "stage_operator_results_v1"), "zip", root / "results")
receipt = {"payload_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           "protocol_sha256": archive["manifest"]["protocol_sha256"],
           "payload_seconds": time.perf_counter() - started,
           "outputs": {str(p.relative_to(root)): {"bytes": p.stat().st_size,
                          "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                       for p in root.rglob("*") if p.is_file() and inputs not in p.parents}}
with (root / "payload_completed.json").open("x") as stream:
    stream.write(json.dumps(receipt, indent=2) + "\\n")
print(json.dumps({"completed": True, **receipt}), flush=True)
'''.replace("PAYLOAD_DATA", encoded)
    destination = ROOT / "learning/stage_operator_payload_v1.py"
    with destination.open("x") as stream:
        stream.write(script)
    with (ROOT / "learning/stage_operator_payload_manifest_v1.json").open("x") as stream:
        stream.write(json.dumps(manifest, indent=2) + "\n")
    compile(script, str(destination), "exec")
    print(json.dumps({"payload_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
                      "payload_bytes": destination.stat().st_size,
                      "protocol_sha256": manifest["protocol_sha256"]}))


if __name__ == "__main__":
    main()
