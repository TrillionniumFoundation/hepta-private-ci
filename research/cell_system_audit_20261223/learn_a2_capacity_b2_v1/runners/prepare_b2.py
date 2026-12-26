#!/usr/bin/env python3
"""Source-only preparation. Never invokes Cargo/rustc/model/scientific modules."""
from pathlib import Path
import runpy
import json
import traceback
C = runpy.run_path(str(Path(__file__).with_name("common_b2.py")))
globals().update({key: value for key, value in C.items() if not key.startswith("__")})

def main():
    manifest = frozen()
    require(not ROOT.exists() and not EVIDENCE.exists(), "new isolated checkout/evidence only")
    require(git("rev-parse", HEAD + "^{tree}", cwd=REPO).decode().strip() == TREE, "available exact published555b")
    EVIDENCE.mkdir(mode=0o700)
    save(EVIDENCE / "PREPARE_BEGIN_B2.json", {
        "product_head": HEAD, "product_tree": TREE, "source_manifest_sha256": SOURCE_SHA,
        "runner_manifest_sha256": runner_guard(), "new_checkout": str(ROOT),
        "cargo_builds": 0, "reader_calls": 0, "native_calls": 0, "dataset_rows": 0,
    })
    commands = [
        (REPO, ["/usr/bin/git", "worktree", "add", "--detach", "--no-checkout", str(ROOT), HEAD]),
        (ROOT, ["/usr/bin/git", "sparse-checkout", "set", "--cone", ".cargo", ".config", "codex-rs", "scripts", "docs/modules", "apps/hepta-ui-shared"]),
        (ROOT, ["/usr/bin/git", "checkout", "--detach", HEAD]),
    ]
    command_results = []
    for index, (cwd, command) in enumerate(commands):
        result = subprocess.run(command, cwd=cwd, capture_output=True)
        write(EVIDENCE / f"PREPARE_COMMAND_{index}.stdout.log", result.stdout)
        write(EVIDENCE / f"PREPARE_COMMAND_{index}.stderr.log", result.stderr)
        record = {"command": command, "cwd": str(cwd), "returncode": result.returncode}
        command_results.append(record)
        save(EVIDENCE / f"PREPARE_COMMAND_{index}.json", record)
        require(result.returncode == 0, "original source-only preparation command failed")
    require(dirty() == {}, "clean exact555b before source installation")
    names = candidates(manifest)
    for name, pin in names.items():
        raw = read(SOURCE / "source" / name)
        require(identity(raw) == pin and not (ROOT / name).exists(), "new example identity and absence")
        write(ROOT / name, raw)
    r1 = load(SOURCE / "history/R1_FINAL_SOURCE_MANIFEST.json")
    protected = {}
    for name, row in r1["files"].items():
        raw = read(ROOT / name)
        expected = {key: row["final"][key] for key in ("bytes", "sha256", "git_blob")}
        require(identity(raw) == expected, "published R1 final source: " + name)
        protected[name] = expected
    for name in ["AGENTS.md", "justfile", "MODULE.bazel.lock", "codex-rs/Cargo.toml",
                 "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml", "codex-rs/.cargo/config.toml",
                 "codex-rs/.config/nextest.toml", "codex-rs/hepta-agentd/Cargo.toml",
                 "codex-rs/hepta-learning-artifacts/Cargo.toml",
                 "codex-rs/hepta-infer-worker-host/Cargo.toml", "scripts/format.py",
                 "scripts/run-nextest.py", "docs/modules/MODULES.json",
                 "apps/hepta-ui-shared/src/chat_transport.rs"]:
        path = ROOT / name
        if not path.exists():
            require(subprocess.run(["/usr/bin/git", "cat-file", "-e", HEAD + ":" + name],
                                   cwd=ROOT, capture_output=True).returncode != 0,
                    "required published build input absent: " + name)
            continue
        raw = read(path)
        require(raw == git("show", HEAD + ":" + name), "build input is exact published bytes")
        protected[name] = identity(raw)
    observed = guards()
    result = {"status": "PREPARED_SOURCE_ONLY", "source_manifest_sha256": SOURCE_SHA,
              "runner_manifest_sha256": runner_guard(), "product_head": HEAD, "product_tree": TREE,
              "checkout": str(ROOT), "commands": command_results, "guards": observed,
              "all17_R1_final_exact": True, "materialized_build_inputs": protected,
              "source_files": names, "cargo_builds": 0, "reader_calls": 0, "native_calls": 0,
              "dataset_rows": 0, "source_tree_before_candidates_was_clean": True}
    save(EVIDENCE / "PREPARED_B2.json", result)
    print(json.dumps({"path": str(EVIDENCE / "PREPARED_B2.json"),
                      **identity(read(EVIDENCE / "PREPARED_B2.json"))}), flush=True)

if __name__ == "__main__":
    try:
        main()
    except BaseException:
        if EVIDENCE.exists() and not (EVIDENCE / "PREPARATION_FAILURE_B2.json").exists():
            save(EVIDENCE / "PREPARATION_FAILURE_B2.json", {
                "status": "FAILED", "traceback": traceback.format_exc(),
                "cargo_builds": 0, "reader_calls": 0, "native_calls": 0, "automatic_retry": False})
        raise
