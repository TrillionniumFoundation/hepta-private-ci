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
    ["cargo", "build", "--locked", "--offline", "--message-format=json", "-p", "codex-hepta-neuron",
     "-p", "codex-hepta-learning-artifacts", "-p", "codex-hepta-contracts", "--all-targets"],
    cwd=root / "codex-rs", text=True, capture_output=True, check=False,
)
(out / "cargo.stdout.jsonl").write_text(result.stdout)
(out / "cargo.stderr.txt").write_text(result.stderr)
if result.returncode:
    raise SystemExit(result.returncode)
wanted = {"codex_hepta_neuron", "codex_hepta_types", "codex_hepta_learning_artifacts",
          "serde_json", "serde", "ed25519_dalek", "codex_hepta_contracts", "pretty_assertions", "tempfile", "rustix"}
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
common = ["rustc", "--edition=2024", "-D", "warnings"]
for directory in sorted({str(p.parent) for p in libraries.values()}):
    common += ["-L", "dependency=" + directory]
for name, path in sorted(libraries.items()):
    common += ["--extern", f"{name}={path}"]
commands = []
for source, binary, extra in [
    ("native_owner_probe.rs", "native_owner_probe", []),
    ("native_owner_probe.rs", "final_use_forward_tests", ["--test"]),
    ("final_use_test_issuer.rs", "final_use_test_issuer", []),
]:
    command = common + extra + [str(pathlib.Path(__file__).with_name(source)), "-o", str(out / binary)]
    commands.append(command)
    # Use the same workspace toolchain pin as Cargo, regardless of the caller cwd.
    subprocess.run(command, cwd=root / "codex-rs", check=True)
(out / "rustc-command.json").write_text(json.dumps(commands, indent=2) + "\n")
print(json.dumps({"binary": str(out / "native_owner_probe"),
                  "linked_crates": sorted(libraries)}))
