"""Compile the CellOwner v2 host against the verified complete canonical crates."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--canonical-build", type=Path, required=True)
    args = ap.parse_args()
    build = args.canonical_build
    original = json.loads((build / "BUILD_RECEIPT.json").read_text())
    manifest = json.loads((build / "canonical_sources.json").read_text())
    for record in manifest["files"]:
        assert hashlib.sha256((build / record["path"]).read_bytes()).hexdigest() == record["sha256"]
    source = Path(__file__).resolve().parent
    executable = build / "hcsn_cell_owner_v2"
    command = ["/home/alex/.cargo/bin/rustc", "--edition=2024", "-O", str(source / "main.rs"),
               "-L", "dependency=" + str(build / "target/debug/deps"), "-o", str(executable)]
    dependencies = original["dependencies"]
    for crate in ("codex_hepta_neuron", "codex_hepta_infer_core", "codex_hepta_types", "serde_json"):
        command.extend(["--extern", crate + "=" + dependencies[crate]])
    result = subprocess.run(command, text=True, capture_output=True)
    (build / "cell_owner_v2_build.stdout").write_text(result.stdout)
    (build / "cell_owner_v2_build.stderr").write_text(result.stderr)
    if result.returncode:
        print(result.stderr)
        raise SystemExit(result.returncode)
    receipt = {"schema": "hcsn.cell-owner-build.v2", "canonical_source_commit": original["source_commit"],
               "canonical_sources_modified": False, "canonical_files": len(manifest["files"]),
               "executable": str(executable), "executable_sha256": hashlib.sha256(executable.read_bytes()).hexdigest(),
               "authored_sources": [{"name": p.name, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                                    for p in sorted(source.glob("*")) if p.is_file()],
               "linked_libraries": {name: hashlib.sha256(Path(dependencies[name]).read_bytes()).hexdigest()
                                    for name in ("codex_hepta_neuron", "codex_hepta_infer_core", "codex_hepta_types", "serde_json")}}
    (build / "CELL_OWNER_V2_BUILD.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
