"""Package the independent Torch script, table and frozen cases without fetches."""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import zlib


HERE = Path(__file__).resolve().parent
WRAPPER = '''"""Frozen independent HCSN backend crosscheck; no network or package installation."""
import argparse
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import traceback
import zlib

BUNDLE = __BUNDLE__

parser = argparse.ArgumentParser()
parser.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
args = parser.parse_args()
output = Path.cwd() / "confined_flow_crosscheck.json"
if output.exists():
    raise FileExistsError("retain prior crosscheck output")
output.write_text(json.dumps({"schema": "hcsn-torch-crosscheck-result-v1",
    "status": "running", "requested_device": args.device,
    "scope": "Execution began; no scientific result is asserted."}) + "\\n")
with tempfile.TemporaryDirectory(prefix="hcsn-crosscheck-") as temp:
    directory = Path(temp)
    for name, item in BUNDLE.items():
        raw = zlib.decompress(base64.b64decode(item["zlib_base64"]))
        if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("embedded source identity mismatch: " + name)
        (directory / name).write_bytes(raw)
    spec = importlib.util.spec_from_file_location("qualified_torch_flow", directory / "torch_crosscheck.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = argparse.Namespace(table=directory / "liquidity_field_table_v1.json",
        cases=directory / "torch_crosscheck_cases_v1.json", device=args.device)
    runtime_probe = {"torch_import_error": module.TORCH_ERROR,
        "torch_version": str(module.torch.__version__) if module.torch is not None else None}
    if args.device == "cuda" and module.torch is not None:
        runtime_probe.update(cuda_available=module.torch.cuda.is_available(),
            cuda_build=module.torch.version.cuda, device_count=module.torch.cuda.device_count())
    print(json.dumps({"runtime_probe": runtime_probe}), flush=True)
    try:
        result = module.run(config)
    except Exception as error:
        result = {"schema": "hcsn-torch-crosscheck-result-v1", "status": "error",
            "requested_device": args.device, "error_type": type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc(limit=6)[-6000:],
            "optimizer_updates": 0}
    result["runtime_probe"] = runtime_probe
    result["provider_exit_scope"] = "Artifact delivery only; scientific status must independently equal pass."
    progress = Path.cwd() / ("confined_flow_crosscheck." + args.device + ".progress.jsonl")
    if not progress.exists():
        progress.write_text(json.dumps({"event": "failure_before_setup",
            "scientific_status": result["status"], "runtime_probe": runtime_probe}) + "\\n")
    result["embedded_sources"] = {name: {k: v for k, v in item.items() if k != "zlib_base64"}
        for name, item in BUNDLE.items()}
    result["wrapper_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + "\\n")
    print(json.dumps({"status": result["status"], "device": args.device,
        "passed_cases": result.get("passed_cases"), "total_cases": result.get("total_cases"),
        "artifact_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
        "error_type": result.get("error_type"), "message": result.get("message"),
        "traceback": result.get("traceback")}), flush=True)
    # The provider exposes artifacts only for normally completed scripts.
    # Keep numerical failure in the artifact and log; delivery is a separate gate.
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("choose a new payload path")
    inputs = [HERE / "torch_crosscheck.py", HERE / "torch_crosscheck_cases_v1.json",
              HERE.parent / "reference/liquidity_field_table_v1.json"]
    bundle = {}
    for path in inputs:
        raw = path.read_bytes()
        bundle[path.name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                             "zlib_base64": base64.b64encode(zlib.compress(raw, 9)).decode()}
    payload = WRAPPER.replace("__BUNDLE__", repr(bundle)).encode()
    compile(payload, args.output.name, "exec")
    args.output.write_bytes(payload)
    print(json.dumps({"path": str(args.output), "sha256": hashlib.sha256(payload).hexdigest(),
                      "bytes": len(payload), "inputs": {k: v["sha256"] for k, v in bundle.items()}}))


if __name__ == "__main__":
    main()
