"""Rebuild the isolated four-crate HCSN qualification from pinned Git objects.

Uses the repository's original just recipes and toolchain. This is a scoped
research workspace, not the complete production dependency graph or CI.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
MAIN = "494689d10dde0883f9140b9ed6c42f1c97833fac"
CRATES = ("hepta-types", "hepta-infer-core", "hepta-neuron", "hepta-learning-artifacts")
RECIPES = ("justfile", "scripts/format.py", "scripts/run-nextest.py", "scripts/just-shell.py",
           "codex-rs/.config/nextest.toml", "codex-rs/rustfmt.toml", "codex-rs/rust-toolchain.toml",
           "codex-rs/.cargo/config.toml")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True,
                        help="Git checkout containing the pinned main objects; no working files are changed.")
    parser.add_argument("--output", type=Path, required=True,
                        help="A new isolated repository directory.")
    args = parser.parse_args()
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)

    def git(*values):
        return subprocess.check_output(["git", "-C", str(args.checkout), *values])

    assert git("rev-parse", MAIN + "^{commit}").decode().strip() == MAIN
    paths = list(RECIPES)
    for crate in CRATES:
        paths.extend(git("ls-tree", "-r", "--name-only", MAIN,
                         "codex-rs/" + crate).decode().splitlines())
    original = {}
    for relative in paths:
        raw = git("show", MAIN + ":" + relative)
        destination = root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw)
        original[relative] = hashlib.sha256(raw).hexdigest()

    workspace = root / "codex-rs"
    shutil.copyfile(HERE / "NATIVE_WORKSPACE_Cargo.toml", workspace / "Cargo.toml")
    shutil.copyfile(HERE / "NATIVE_V6_CARGO.lock", workspace / "Cargo.lock")
    patch = HERE.parent / "native_integration_patch/codex-rs"
    for relative in ("hepta-neuron/src/lib.rs", "hepta-neuron/src/hcsn_qvi.rs"):
        shutil.copyfile(patch / relative, workspace / relative)
    tests = HERE / "native_test_sources"
    for name in ("hcsn_qvi_golden.rs", "hcsn_qvi_trained_predictions.rs"):
        destination = workspace / "hepta-neuron/tests" / name
        destination.parent.mkdir(exist_ok=True)
        shutil.copyfile(tests / name, destination)
    shutil.copytree(HERE.parent / "hcsn_qvi_native/fixtures",
                    workspace / "hepta-neuron/fixtures/hcsn_qvi",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    artifact_src = workspace / "hepta-learning-artifacts/src"
    shutil.copyfile(tests / "hcsn_python_interop_tests.rs",
                    artifact_src / "hcsn_python_interop_tests.rs")
    with (artifact_src / "pft_boundary_candidate_tests.rs").open("a") as stream:
        stream.write('\ninclude!("hcsn_python_interop_tests.rs");\n')
    with (workspace / "hepta-learning-artifacts/Cargo.toml").open("a") as stream:
        stream.write('\ncodex-hepta-neuron = { path = "../hepta-neuron" }\n')
    interop = workspace / "interop"
    interop.mkdir()
    for name in ("handoff.bin", "candidate.bin", "solver_record.json", "linear_check.json",
                 "forward_check.json", "worker_receipt.json"):
        shutil.copyfile(HERE / "qualification_v6" / name, interop / name)
    shutil.copyfile(tests / "prediction.bin", interop / "prediction.bin")
    # A separate Git baseline makes just fmt's changed-file scope reproducible.
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=HCSN qualification",
                    "-c", "user.email=hcsn-qualification@example.invalid",
                    "commit", "-qm", "Pinned isolated qualification baseline"], check=True)
    selected = ["codex-rs/hepta-neuron/src/hcsn_qvi.rs",
                "codex-rs/hepta-neuron/tests/hcsn_qvi_golden.rs",
                "codex-rs/hepta-neuron/tests/hcsn_qvi_trained_predictions.rs",
                "codex-rs/hepta-learning-artifacts/src/hcsn_python_interop_tests.rs"]
    subprocess.run(["git", "-C", str(root), "rm", "--cached", "--", *selected],
                   capture_output=True, check=True)
    record = {"main": MAIN, "original_source_sha256": original,
              "scope": "four real crates; isolated research dev-dependency; no agentd build or production authorization"}
    (root / "SOURCE_IDENTITY.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({"output": str(root), "original_files": len(original),
                      "original_nextest_configuration_requires_complete_main_workspace": True,
                      "isolated_nextest_outcome": "exit96: package overrides refer to omitted packages; do not modify the config to claim a repository gate pass",
                      "commands_from_codex_rs": [
                          "just test --offline --release -p codex-hepta-neuron --test hcsn_qvi_golden --test hcsn_qvi_trained_predictions",
                          "just test --offline --release -p codex-hepta-learning-artifacts -E test(pft_boundary_candidate)",
                          "just fix --offline -p codex-hepta-neuron", "just fmt"]}))


if __name__ == "__main__":
    main()
