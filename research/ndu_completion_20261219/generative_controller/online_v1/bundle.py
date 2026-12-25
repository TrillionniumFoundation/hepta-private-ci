"""Bind frozen critic weights and target-free inputs to the online actor source."""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fit", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    raw_inputs = json.loads((HERE.parent/"new_cohort/generation_v1/INPUTS.json").read_text())
    raw_inputs["packets"] = [p for p in raw_inputs["packets"] if p["experimental_split"] == "sealed_test"]
    inputs_raw = json.dumps(raw_inputs, indent=2, sort_keys=True, allow_nan=False) + "\n"
    payloads = {"INPUTS.json": inputs_raw,
                "ONLINE_GATE.json": (args.fit/"ONLINE_GATE.json").read_text(),
                "CRITICS_FIXED_BEFORE_TEST_SCORING.json": (args.fit/"CRITICS_FIXED_BEFORE_TEST_SCORING.json").read_text()}
    plan = json.loads((HERE/"PLAN_TEMPLATE.json").read_text())
    plan["frozen_artifacts"] = {name: {"bytes": len(raw.encode()), "sha256": sha(raw.encode())} for name, raw in payloads.items()}
    inference = (HERE.parent/"critic_inference.py").read_text()
    contract = (HERE/"online_contract.py").read_text()
    gate = json.loads(payloads["ONLINE_GATE.json"])
    fixed = json.loads(payloads["CRITICS_FIXED_BEFORE_TEST_SCORING.json"])
    from online_contract import admit
    import sys
    sys.path.insert(0, str(HERE.parent))
    from critic_inference import ARITHMETIC
    admit(plan, raw_inputs, gate, fixed, plan["frozen_artifacts"], sha(inference.encode()), ARITHMETIC)
    source = (HERE/"run_cloud.py").read_text()
    constants = {"PLAN": plan, "INPUTS": raw_inputs, "GATE": gate, "CRITIC_FIXED": fixed}
    bundle = "import hashlib,json,sys,types\n"
    for name, code in (("critic_inference", inference), ("online_contract", contract)):
        bundle += "_code=" + repr(code) + "\n"
        bundle += "assert hashlib.sha256(_code.encode()).hexdigest()==" + repr(sha(code.encode())) + "\n"
        bundle += "_module=types.ModuleType(" + repr(name) + ")\nsys.modules[" + repr(name) + "]=_module\nexec(compile(_code," + repr(name+".py") + ",'exec'),_module.__dict__)\n"
    for name, value in constants.items():
        bundle += name + "=json.loads(" + repr(json.dumps(value, sort_keys=True)) + ")\n"
    for name, value in {"INPUTS_RAW": inputs_raw, "GATE_RAW": payloads["ONLINE_GATE.json"],
                        "CRITIC_FIXED_RAW": payloads["CRITICS_FIXED_BEFORE_TEST_SCORING.json"],
                        "INFERENCE_SHA256": sha(inference.encode()), "SOURCE": source,
                        "SOURCE_SHA256": sha(source.encode())}.items():
        bundle += name + "=" + repr(value) + "\n"
    bundle += "assert hashlib.sha256(SOURCE.encode()).hexdigest()==SOURCE_SHA256\nexec(compile(SOURCE,'frozen_online_control.py','exec'))\n"
    compile(bundle, "cloud_task.py", "exec")
    assert len(bundle.encode()) <= 262144
    payloads.update({"PLAN.json": json.dumps(plan, indent=2, sort_keys=True)+"\n", "cloud_task.py": bundle})
    for name, raw in payloads.items():
        (args.out/name).write_text(raw)
    manifest = {"schema": "hepta.ndu.online-source-manifest.v1", "sealed_targets_read": False,
                "files": [{"path": name, "bytes": len(raw.encode()), "sha256": sha(raw.encode())} for name, raw in payloads.items()],
                "source_files": [{"path": name, "sha256": sha(raw.encode())} for name, raw in
                                 (("run_cloud.py", source), ("online_contract.py", contract), ("critic_inference.py", inference))]}
    (args.out/"SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)+"\n")
    print(json.dumps({"bundle_bytes": len(bundle.encode()), "bundle_sha256": sha(bundle.encode()), "target_bytes": 0}))


if __name__ == "__main__":
    main()
