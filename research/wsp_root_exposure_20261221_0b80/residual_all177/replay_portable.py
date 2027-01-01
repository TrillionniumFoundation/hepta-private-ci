"""Relocate verified frozen bytes and run an explicitly new replication."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def identity(path):
    h, n = hashlib.sha256(), 0
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b); n += len(b)
    return {"bytes": n, "sha256": h.hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", required=True, type=Path)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    protocol_path, index_path = HERE / "PROTOCOL.json", HERE / "INPUT_INDEX.json"
    protocol = json.loads(protocol_path.read_bytes())
    index = json.loads(index_path.read_bytes())
    required = dict(protocol["file_inputs"])
    for case in index["cases"]:
        required[case["r3_actions_path"]] = case["r3_actions_pin"]
        for row in case["r3_values"].values():
            required[row["path"]] = row["pin"]
    sizes = {p["bytes"] for p in required.values()}
    known = {}
    for folder in (HERE, args.assets.resolve()):
        for path in folder.rglob("*"):
            if path.is_file() and path.stat().st_size in sizes:
                p = identity(path)
                known[(p["bytes"], p["sha256"])] = path.resolve()
    missing = {old: p for old, p in required.items()
               if (p["bytes"], p["sha256"]) not in known}
    if missing:
        print(json.dumps({"missing_verified_assets": missing}, indent=2))
        return 2
    relocated = {old: known[(p["bytes"], p["sha256"])] for old, p in required.items()}
    run = args.run.resolve()
    run.mkdir(parents=True, exist_ok=False)
    frozen = run / "frozen"
    frozen.mkdir()
    shutil.copyfile(protocol_path, frozen / "ORIGINAL_PROTOCOL.json")
    shutil.copyfile(index_path, frozen / "ORIGINAL_INPUT_INDEX.json")
    original_source = next(old for old in required if Path(old).name == "qualify.py")
    shutil.copyfile(relocated[original_source], frozen / "qualify.py")
    relocated[original_source] = frozen / "qualify.py"
    for key, filename in (("value_core", "value_core.py"), ("gate_core", "residual_gate_core.py")):
        old = protocol[key]
        shutil.copyfile(relocated[old], frozen / filename)
        relocated[old] = frozen / filename
    for case in index["cases"]:
        case["r3_actions_path"] = str(relocated[case["r3_actions_path"]])
        for row in case["r3_values"].values():
            row["path"] = str(relocated[row["path"]])
    new_index = frozen / "INPUT_INDEX.json"
    new_index.write_text(json.dumps(index, sort_keys=True, indent=2) + "\n")
    old_index = next(old for old in required if Path(old).name == "INPUT_INDEX.json")
    relocated[old_index] = new_index
    new_inputs = {}
    for old, p in protocol["file_inputs"].items():
        new_inputs[str(relocated[old])] = identity(new_index) if old == old_index else p
    for key, value in list(protocol.items()):
        if isinstance(value, str) and value in relocated:
            protocol[key] = str(relocated[value])
    protocol["file_inputs"] = new_inputs
    protocol["output_directory"] = str(run / "results")
    protocol["relocation"] = {"original_protocol": identity(protocol_path),
                              "original_input_index": identity(index_path),
                              "scope": "Paths only; all scientific asset bytes and original executable source unchanged. This is a new replication."}
    (frozen / "PROTOCOL.json").write_text(json.dumps(protocol, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"prepared": str(frozen), "protocol": identity(frozen / "PROTOCOL.json")}), flush=True)
    if args.prepare_only:
        return 0
    return subprocess.run([sys.executable, "-B", str(frozen / "qualify.py")], check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
