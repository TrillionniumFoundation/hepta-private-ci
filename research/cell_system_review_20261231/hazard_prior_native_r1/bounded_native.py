"""Frozen research controller for the unchanged original disposable child.

No owner, security sandbox, compiler, production admission or automatic retry.
Every original request, full output, stdout, stderr and receipt is retained.
"""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time

CHILD_SHA = "1d298396e97b6d362bcd51121eff1d2f411305133fadb1c974477b2dd9052c29"
ENGINE_SHA = "a1446d70fd47a09c8da5c4168ad84ead395b4f7669a4c21e2932dcfa221bb263"


def invoke(root, label, source):
    directory = Path(root)/"calls"
    directory.mkdir(exist_ok=True)
    child = Path(root)/"original_tools/hia_selfhost_child.py"
    image = Path(root)/"artifacts/gaussian_pairwise_frame.so"
    if sha256(child.read_bytes()).hexdigest() != CHILD_SHA:
        raise ValueError("original child identity")
    if sha256(image.read_bytes()).hexdigest() != ENGINE_SHA:
        raise ValueError("original emitted artifact identity")
    source_path = directory/(label+".input.bin")
    output_path = directory/(label+".output.bin")
    request_path = directory/(label+".request.json")
    receipt_path = directory/(label+".receipt.json")
    for p in (source_path, output_path, request_path, receipt_path,
              directory/(label+".stdout.log"), directory/(label+".stderr.log")):
        if p.exists():
            raise FileExistsError("original invocation cannot be replayed: "+str(p))
    with source_path.open("xb") as f:
        f.write(source)
    request = {"format": "linked-selfhost", "image": str(image.resolve()),
               "image_sha256": ENGINE_SHA, "source": str(source_path.resolve()),
               "source_sha256": sha256(source).hexdigest(), "capacity": 17584,
               "workspace_size": 0, "workspace_fill": 0,
               "output": str(output_path.resolve())}
    with request_path.open("x") as f:
        f.write(json.dumps(request, sort_keys=True)+"\n")
    started = time.monotonic_ns()
    try:
        process = subprocess.run([sys.executable, "-I", "-S", "-B", str(child), str(request_path)],
                                 cwd=directory, capture_output=True, timeout=20)
        stdout, stderr = process.stdout, process.stderr
        if process.returncode == 0:
            try:
                result = json.loads(stdout)
            except (ValueError, UnicodeError):
                result = {"status": "invalid_child_receipt", "returncode": 0}
        else:
            result = {"status": "child_failed", "returncode": process.returncode}
    except subprocess.TimeoutExpired as error:
        stdout, stderr = error.stdout or b"", error.stderr or b""
        result = {"status": "timeout", "wall_limit_seconds": 20}
    (directory/(label+".stdout.log")).write_bytes(stdout)
    (directory/(label+".stderr.log")).write_bytes(stderr)
    result.update(case=label, input_sha256=sha256(source).hexdigest(), input_bytes=len(source),
                  wall_elapsed_ns=time.monotonic_ns()-started, runner_sha256=CHILD_SHA)
    unchanged = (sha256(child.read_bytes()).hexdigest() == CHILD_SHA
                 and sha256(image.read_bytes()).hexdigest() == ENGINE_SHA
                 and source_path.read_bytes() == source)
    result["original_inputs_unchanged"] = unchanged
    with receipt_path.open("x") as f:
        f.write(json.dumps(result, sort_keys=True, indent=2)+"\n")
    if not unchanged or result.get("status") != "returned":
        raise RuntimeError("original native call did not complete normally: "+label)
    output = output_path.read_bytes()
    if len(output) != 17584 or sha256(output).hexdigest() != result["output_sha256"]:
        raise RuntimeError("full original output identity: "+label)
    if (not result["source_unchanged"] or result["abi_status"] != 0
            or result["return_encoding"] != "zero-extended-u32"):
        raise RuntimeError("native original input or return ABI: "+label)
    return result, output
