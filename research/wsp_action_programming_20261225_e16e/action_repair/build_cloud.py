import argparse
import hashlib
import json
from pathlib import Path


def pin(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--constraints", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--remote-input", required=True)
    parser.add_argument("--task-id", required=True)
    options = parser.parse_args()
    if not Path(options.remote_input).is_absolute():
        raise ValueError("the declared remote input must be absolute")
    root = Path(__file__).resolve().parent
    output = options.output
    output.mkdir(exist_ok=False)
    protocol_bytes = (root / "PROTOCOL.json").read_bytes()
    contract = json.loads(protocol_bytes)
    constraints_path = options.constraints
    constraints = constraints_path.read_bytes()
    contract["input_sha256"] = pin(constraints)["sha256"]
    contract["protocol"] = pin(protocol_bytes)
    solver = (root / "fit_actions.py").read_bytes()
    runner = (root / "cloud_entry.py").read_bytes()
    contract["solver"] = pin(solver)
    contract["runner"] = pin(runner)
    prefix = "CONTRACT = " + repr(contract) + "\n"
    environment = 'import os\nfor variable in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):\n    os.environ[variable] = "1"\n'
    source = prefix.encode() + environment.encode() + solver + b"\n" + runner
    (output / "SOURCE.py").write_bytes(source)
    manifest = {"schema": "hepta-private-input-manifest-v1", "owning_task": options.task_id,
                "is_private": True, "license_name": "Hepta-Private-Research", "total_bytes": len(constraints),
                "files": [{"name": "CONSTRAINTS.private.npz", "path": options.remote_input, **pin(constraints)}]}
    (output / "INPUT_MANIFEST.private.json").write_text(json.dumps(manifest, indent=2) + "\n")
    receipt = {"source": pin(source), "constraints": pin(constraints), "protocol": pin(protocol_bytes),
               "solver": pin(solver), "runner": pin(runner), "scientific_fit_calls": 0,
               "runtime_resource": "private-ml-cpu600-as16g-art96m-v1"}
    (output / "BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
