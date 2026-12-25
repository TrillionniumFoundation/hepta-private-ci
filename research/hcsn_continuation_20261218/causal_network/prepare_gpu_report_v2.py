"""Reuse frozen numerical oracles; revise reporting and the advertised runtime cap."""

import ast
import hashlib
import json
from pathlib import Path


def main():
    root = Path(__file__).parent
    old = root / "gpu_run_v1"
    out = root / "gpu_run_v2"
    out.mkdir(exist_ok=False)
    preparation = json.loads((old / "preparation.json").read_text())
    source = (old / "hcsn_gpu_job_v1.py").read_text()
    if hashlib.sha256(source.encode()).hexdigest() != preparation["source_sha256"]:
        raise RuntimeError("old source freeze mismatch")
    payload = json.loads((old / "gpu_payload_v1.json").read_text())
    expected = payload.pop("payload_sha256")
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if hashlib.sha256(canonical(payload).encode()).hexdigest() != expected:
        raise RuntimeError("old payload mismatch")
    frozen_oracles = hashlib.sha256(canonical([payload["oracles"], payload["batches"]]).encode()).hexdigest()
    payload["gpu_protocol"]["schema"] = "hcsn-causal-network-torch-qualification-v2"
    payload["gpu_protocol"]["allocation_limit_seconds"] = 600
    payload["gpu_protocol"]["deadline_seconds"] = 480
    payload["gpu_protocol"]["reporter_revision"] = "finite JSON summaries and atomic partial artifacts after each record"
    for name in ("gpu_qualify.py", "prepare_gpu_report_v2.py"):
        payload["source_hashes"][name] = hashlib.sha256((root / name).read_bytes()).hexdigest()
    modules = {name: (root / (name + ".py")).read_text() for name in ("torch_transport", "gpu_qualify")}
    if hashlib.sha256(modules["torch_transport"].encode()).hexdigest() != payload["source_hashes"]["torch_transport.py"]:
        raise RuntimeError("numerical backend must remain byte-identical")
    payload["payload_sha256"] = hashlib.sha256(canonical(payload).encode()).hexdigest()
    raw = canonical(payload)
    lines = source.splitlines()
    if sum(line.startswith("PAYLOAD = ") for line in lines) != 1 or sum(line.startswith("MODULES = ") for line in lines) != 1:
        raise RuntimeError("unexpected frozen entry structure")
    lines = [f"PAYLOAD = json.loads({raw!r})" if line.startswith("PAYLOAD = ") else
             f"MODULES = {modules!r}" if line.startswith("MODULES = ") else line for line in lines]
    revised = "\n".join(lines) + "\n"
    ast.parse(revised)
    if len(revised.encode()) > 256 * 1024:
        raise RuntimeError("official source budget exceeded")
    (out / "hcsn_gpu_job_v2.py").write_text(revised)
    (out / "gpu_payload_v2.json").write_text(raw + "\n")
    receipt = {"source_sha256": hashlib.sha256(revised.encode()).hexdigest(),
               "source_bytes": len(revised.encode()), "payload_sha256": payload["payload_sha256"],
               "reused_oracles_sha256": frozen_oracles, "new_scientific_runs": 0,
               "prior_source_sha256": preparation["source_sha256"],
               "reason": "pre-allocation reporter repair and provider-advertised 600-second cap"}
    (out / "preparation.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
