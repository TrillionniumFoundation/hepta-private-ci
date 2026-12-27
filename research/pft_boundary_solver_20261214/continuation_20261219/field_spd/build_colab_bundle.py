"""Build a private, self-contained CPU replay without model downloads.

The generated bundle embeds private manuscript arrays. Publish this builder
and its hash manifest, never the generated bundle or raw array payload.
"""

import argparse
import base64
import hashlib
import json
import zlib
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arrays", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).parent
    files = {name: (root / name).read_bytes()
             for name in ["field_spd.py", "run_archive.py", "test_field_spd.py"]}
    files["arrays.json"] = args.arrays.read_bytes()
    files["protocol.json"] = args.protocol.read_bytes()
    hashes = {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}
    if hashes["arrays.json"] != "88cea33b215e46b736486b2270e7f4b3adb21241e72ef22f7ccea55e892fffa8":
        raise ValueError("unexpected array payload")
    if hashes["protocol.json"] != "f0160ec4ba4ead00b68bebe41ee2f044db1aadb872125ec5782151c425bdd451":
        raise ValueError("unexpected archive protocol")
    encoded = {name: base64.b64encode(zlib.compress(raw, 9)).decode() for name, raw in files.items()}
    prefix = '''import os
for key in ["OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"]:
    os.environ[key] = "1"
import base64, datetime, hashlib, io, json, sys, time, types, unittest, zlib
from pathlib import Path
began = time.perf_counter()
'''
    body = '''
raw = {name: zlib.decompress(base64.b64decode(value)) for name, value in encoded.items()}
for name, data in raw.items():
    if hashlib.sha256(data).hexdigest() != expected_hashes[name]:
        raise ValueError("embedded component identity mismatch: " + name)
modules = {}
for filename in ["field_spd.py", "run_archive.py", "test_field_spd.py"]:
    name = filename[:-3]
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec(compile(raw[filename], filename, "exec"), module.__dict__)
    modules[name] = module
stream = io.StringIO()
tests = unittest.TextTestRunner(stream=stream, verbosity=2).run(
    unittest.defaultTestLoader.loadTestsFromModule(modules["test_field_spd"]))
if not tests.wasSuccessful():
    Path("result.json").write_text(json.dumps({"passed": False, "test_log": stream.getvalue()}))
    raise RuntimeError("independent numeric checks failed")
result = modules["run_archive"].run(json.loads(raw["arrays.json"]), json.loads(raw["protocol.json"]))
result["new_source_sha256"] = {k: v for k, v in expected_hashes.items() if k.endswith(".py")}
result["protocol_sha256"] = expected_hashes["protocol.json"]
result["bundle_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
result["independent_checks"] = {"tests": tests.testsRun, "failures": len(tests.failures),
                              "errors": len(tests.errors), "log": stream.getvalue()}
result["execution_wall_seconds"] = time.perf_counter() - began
result["artifact_created_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
Path("result.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\\n")
print(json.dumps({"passed": result["passed"], "summary": result["summary"],
                  "independent_checks": tests.testsRun}, indent=2))
'''
    script = (prefix + "encoded = " + repr(encoded) + "\nexpected_hashes = " + repr(hashes) + "\n" + body).encode()
    if len(script) > 256 * 1024:
        raise ValueError("bundle exceeds selected cloud adapter code limit")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(script)
    manifest = {"schema": "hepta.pft.field-spd-freeze.v1", "component_sha256": hashes,
                "bundle_sha256": hashlib.sha256(script).hexdigest(), "bundle_bytes": len(script),
                "private_bundle": True, "input_class": "previously observed fixed manuscript archive",
                "cloud_scope": "independent CPU numeric replay; no training or final test",
                "resource_profile": "legacy-600s-32m-v1", "wall_seconds": 300,
                "artifact": "result.json", "new_benchmark_selection": False}
    args.manifest.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
