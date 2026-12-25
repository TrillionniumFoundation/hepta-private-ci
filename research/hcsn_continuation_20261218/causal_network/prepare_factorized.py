"""Freeze the new implementation and runner while reusing every old oracle."""

import ast
import hashlib
import json
from pathlib import Path


def main():
    root = Path(__file__).parent
    old = json.loads((root / "gpu_run_v2/gpu_payload_v2.json").read_text())
    expected = old.pop("payload_sha256")
    canonical = lambda value: json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if hashlib.sha256(canonical(old).encode()).hexdigest() != expected:
        raise RuntimeError("retained v2 oracle payload changed")
    for name in ("torch_transport.py", "gpu_qualify.py"):
        if hashlib.sha256((root/name).read_bytes()).hexdigest() != old["source_hashes"][name]:
            raise RuntimeError("retained numerical backend/helper changed: " + name)
    protocol = json.loads((root / "factorized_protocol_v1.json").read_text())
    names = ("torch_transport", "torch_factorized", "gpu_qualify", "factorized_checks", "factorized_gpu_qualify")
    modules = {name: (root/(name+".py")).read_text() for name in names}
    sources = {name+".py": hashlib.sha256(source.encode()).hexdigest() for name, source in modules.items()}
    for name in ("prepare_factorized.py", "factorized_protocol_v1.json"):
        sources[name] = hashlib.sha256((root/name).read_bytes()).hexdigest()
    payload = {"config": old["config"], "oracles": old["oracles"], "batches": old["batches"],
               "factorized_protocol": protocol, "source_hashes": sources,
               "reused_payload_sha256": expected,
               "reused_oracles_sha256": hashlib.sha256(canonical([old["oracles"], old["batches"]]).encode()).hexdigest()}
    payload["payload_sha256"] = hashlib.sha256(canonical(payload).encode()).hexdigest()
    script = (
        "import os, sys, json, hashlib, types\n"
        "os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')\n"
        f"PAYLOAD = json.loads({canonical(payload)!r})\n"
        f"MODULES = {modules!r}\n"
        "expected = PAYLOAD.pop('payload_sha256')\n"
        "if hashlib.sha256(json.dumps(PAYLOAD,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest() != expected: raise RuntimeError('payload changed')\n"
        "PAYLOAD['payload_sha256'] = expected\n"
        "package = types.ModuleType('causal_network'); package.__path__ = []\n"
        "sys.modules['causal_network'] = package\n"
        "for name, source in MODULES.items():\n"
        "    if hashlib.sha256(source.encode()).hexdigest() != PAYLOAD['source_hashes'][name+'.py']: raise RuntimeError('module changed')\n"
        "    module = types.ModuleType('causal_network.'+name); module.__package__ = 'causal_network'\n"
        "    sys.modules[module.__name__] = module; setattr(package, name, module)\n"
        "    exec(compile(source,name+'.py','exec'),module.__dict__)\n"
        "sys.modules['causal_network.factorized_gpu_qualify'].main(PAYLOAD)\n"
    )
    ast.parse(script)
    if len(script.encode()) > 262144:
        raise RuntimeError("official source budget exceeded")
    out = root / "factorized_run_v1"
    out.mkdir(exist_ok=False)
    (out / "hcsn_factorized_job_v1.py").write_text(script)
    (out / "payload.json").write_text(canonical(payload)+"\n")
    receipt = {"source_sha256": hashlib.sha256(script.encode()).hexdigest(), "source_bytes": len(script.encode()),
               "payload_sha256": payload["payload_sha256"], "source_hashes": sources,
               "reused_payload_sha256": expected, "reused_oracles_sha256": payload["reused_oracles_sha256"],
               "new_scientific_evaluations": 0, "artifacts": protocol["artifacts"]}
    (out / "preparation.json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    main()
