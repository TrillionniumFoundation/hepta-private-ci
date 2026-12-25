"""Freeze independent batch oracles and a self-contained official-runner payload."""

import argparse
import ast
import hashlib
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .model import initial, rollout
from .adjoint import backward
from .qualify_common import fixture, cotangents, pack_gradient


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).parent
    config = json.loads((root / "protocol_v1.json").read_text())
    gpu = json.loads((root / "gpu_protocol_v1.json").read_text())
    old = json.loads((root / "results/run_v1/summary.json").read_text())
    if not old["passed"] or old["sources_before"] != old["sources_after"]:
        raise RuntimeError("qualified independent CPU oracle is required")
    hashes = dict(old["sources_before"])
    for name, expected in hashes.items():
        if hashlib.sha256((root.parent.parent / name).read_bytes()).hexdigest() != expected:
            raise RuntimeError("CPU oracle source identity changed: " + name)
    for name in ("torch_transport.py", "gpu_qualify.py", "gpu_protocol_v1.json", "prepare_gpu.py"):
        hashes[name] = hashlib.sha256((root / name).read_bytes()).hexdigest()
    payload = {"config": config, "gpu_protocol": gpu, "source_hashes": hashes,
               "oracles": {}, "batches": {}}
    with threadpool_limits(limits=1):
        for steps in gpu["case_steps"]:
            payload["oracles"][str(steps)] = json.loads((root / f"results/run_v1/oracle_{steps}.json").read_text())
            net, b, u = fixture(config, steps)
            upstream, terminal = cotangents(net, steps)
            inputs = np.stack((u, 0.7 * u + 0.13, u[::-1] - 0.09))
            outputs, gradients = [], []
            for sample in inputs:
                result = rollout(net, initial(net, b), sample, record=True)
                outputs.append(result["intensity"])
                gradients.append(pack_gradient(backward(result["tape"], upstream, terminal)))
            gradients = np.stack(gradients)
            payload["batches"][str(steps)] = {
                "inputs": inputs.tolist(), "intensity": np.stack(outputs).tolist(),
                "shared_gradient": gradients[:, :24].sum(0).tolist(),
                "input_gradient": gradients[:, 24:].reshape(3, steps, 2).tolist()}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    payload["payload_sha256"] = hashlib.sha256(raw.encode()).hexdigest()
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    (out / "gpu_payload_v1.json").write_text(raw + "\n")
    modules = {name: (root / (name + ".py")).read_text() for name in ("torch_transport", "gpu_qualify")}
    script = (
        "import os, sys, json, hashlib, types\n"
        "os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')\n"
        f"PAYLOAD = json.loads({raw!r})\n"
        f"MODULES = {modules!r}\n"
        "expected = PAYLOAD.pop('payload_sha256')\n"
        "actual = hashlib.sha256(json.dumps(PAYLOAD,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()\n"
        "if actual != expected: raise RuntimeError('payload digest mismatch')\n"
        "PAYLOAD['payload_sha256'] = expected\n"
        "package = types.ModuleType('causal_network'); package.__path__ = []\n"
        "sys.modules['causal_network'] = package\n"
        "for name, source in MODULES.items():\n"
        "    if hashlib.sha256(source.encode()).hexdigest() != PAYLOAD['source_hashes'][name+'.py']: raise RuntimeError('source digest mismatch')\n"
        "    module = types.ModuleType('causal_network.'+name); module.__package__ = 'causal_network'\n"
        "    sys.modules[module.__name__] = module\n"
        "    exec(compile(source, name+'.py', 'exec'), module.__dict__)\n"
        "sys.modules['causal_network.gpu_qualify'].main(PAYLOAD)\n"
    )
    ast.parse(script)
    if len(script.encode()) > 256 * 1024:
        raise RuntimeError("source exceeds official Colab adapter bound")
    target = out / "hcsn_gpu_job_v1.py"
    target.write_text(script)
    receipt = {"payload_sha256": payload["payload_sha256"], "source_bytes": len(script.encode()),
               "source_sha256": hashlib.sha256(script.encode()).hexdigest(),
               "artifacts": gpu["artifacts"], "cpu_oracle_summary_sha256":
               hashlib.sha256((root / "results/run_v1/summary.json").read_bytes()).hexdigest()}
    (out / "preparation.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
