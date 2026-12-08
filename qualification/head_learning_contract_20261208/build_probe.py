#!/usr/bin/env python3
"""Link the research caller to real workspace crates without new Cargo dependencies."""
import argparse
import json
import pathlib
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("--workspace", type=pathlib.Path, required=True)
parser.add_argument("--out", type=pathlib.Path, required=True)
args = parser.parse_args()
root = args.workspace.resolve()
out = args.out.resolve()
out.mkdir(parents=True, exist_ok=True)
result = subprocess.run(
    ["cargo", "build", "--offline", "--message-format=json", "-p", "codex-hepta-neuron",
     "-p", "codex-hepta-learning-artifacts"],
    cwd=root / "codex-rs", text=True, capture_output=True, check=False,
)
(out / "cargo.stdout.jsonl").write_text(result.stdout)
(out / "cargo.stderr.txt").write_text(result.stderr)
if result.returncode:
    raise SystemExit(result.returncode)
wanted = {"codex_hepta_neuron", "codex_hepta_types", "codex_hepta_learning_artifacts",
          "serde_json", "ed25519_dalek"}
libraries = {}
for line in result.stdout.splitlines():
    item = json.loads(line)
    if item.get("reason") != "compiler-artifact":
        continue
    name = item["target"]["name"]
    candidates = [pathlib.Path(p) for p in item["filenames"] if p.endswith(".rlib")]
    if name in wanted and len(candidates) == 1:
        libraries[name] = candidates[0]
if set(libraries) != wanted:
    raise SystemExit(f"missing real libraries: {wanted - set(libraries)}")
command = ["rustc", "--edition=2024", "-D", "warnings",
           str(pathlib.Path(__file__).with_name("native_owner_probe.rs")),
           "-o", str(out / "native_owner_probe")]
for directory in sorted({str(p.parent) for p in libraries.values()}):
    command += ["-L", "dependency=" + directory]
for name, path in sorted(libraries.items()):
    command += ["--extern", f"{name}={path}"]
(out / "rustc-command.json").write_text(json.dumps(command, indent=2) + "\n")
subprocess.run(command, check=True)
print(json.dumps({"binary": str(out / "native_owner_probe"),
                  "linked_crates": sorted(libraries)}))
