"""Replay the private two-snapshot diagnostic in independent clean checkouts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

MAIN = "b738c187016371a60165fdf82ca2a57112f5082a"
RESEARCH = "8b538954e3db0763b9eb24b6159d17b80f286f26"
HERE = Path(__file__).resolve().parent


def run(cmd, cwd, env, output=None):
    p = subprocess.run(cmd, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, check=False)
    if output:
        output.write_text(p.stdout + p.stderr)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} failed ({p.returncode})\n{p.stderr[-1800:]}\n{p.stdout[-1200:]}")
    return p.stdout


def positive_pin(path, rev):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=path, text=True).strip()
    clean = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "codex-rs", "qualification"],
                           cwd=path)
    if actual != rev or clean.returncode:
        raise ValueError(f"A clean checkout at {rev} is required for the named paths.")


def build_workspace(original, dest, roots, probe=False):
    manifest = (original / "Cargo.toml").read_text()
    workspace = tomllib.loads(manifest)["workspace"]["dependencies"]
    pending, packages, used = list(roots), set(), set()
    while pending:
        name = pending.pop()
        if name in packages:
            continue
        packages.add(name)
        def collect(group):
            for key, val in group.items():
                if not isinstance(val, dict):
                    continue
                if val.get("workspace") is True and key in workspace:
                    used.add(key)
                    entry = workspace[key]
                    if isinstance(entry, dict) and "path" in entry:
                        pending.append(entry["path"])
                if "path" in val:
                    nested = (original / name / val["path"]).resolve()
                    if (nested / "Cargo.toml").exists():
                        pending.append(str(nested.relative_to(original)))
                collect(val)
        collect(tomllib.loads((original / name / "Cargo.toml").read_text()))
    for name in packages:
        shutil.copytree(original / name, dest / name)
    lines = manifest.splitlines()
    inherited = []
    for key in sorted(used):
        index = next(i for i, line in enumerate(lines) if line.startswith(key + " = "))
        value = lines[index]
        while True:
            try:
                tomllib.loads(value)
                break
            except tomllib.TOMLDecodeError:
                index += 1
                value += "\n" + lines[index]
        inherited.append(value)
    if probe:
        packages.add("consumer-probe")
        p = dest / "consumer-probe"
        (p / "src").mkdir(parents=True)
        (p / "Cargo.toml").write_text('[package]\nname="consumer-probe"\nversion="0.1.0"\n'
            'edition="2024"\n[dependencies]\ncodex-hepta-bellman-operator={path="../hepta-bellman-operator"}\n'
            'codex-hepta-types={path="../hepta-types"}\n')
        shutil.copy(HERE / "main_consumer_probe.rs", p / "src/main.rs")
    (dest / "Cargo.toml").write_text('[workspace]\nmembers=' + json.dumps(sorted(packages))
        + '\nresolver="2"\n[workspace.package]\nversion="0.0.0"\nedition="2024"\nlicense="Apache-2.0"\n'
        + '[workspace.lints.rust]\nunsafe_code="warn"\n[workspace.dependencies]\n'
        + "\n".join(inherited) + "\n")
    shutil.copy(original / "Cargo.lock", dest / "Cargo.lock")


def libtest(workspace, package, env, log):
    raw = run(["cargo", "build", "--tests", "-p", package, "--message-format=json-render-diagnostics"],
              workspace, env, log)
    return next(row["executable"] for ln in raw.splitlines()
                if (row := json.loads(ln)).get("executable") and row["target"]["kind"] == ["lib"])


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--main", required=True, type=Path)
    cli.add_argument("--research", required=True, type=Path)
    cli.add_argument("--output", required=True, type=Path)
    args = cli.parse_args()
    mainrepo, research, output = (a.resolve() for a in (args.main, args.research, args.output))
    positive_pin(mainrepo, MAIN)
    positive_pin(research, RESEARCH)
    output.mkdir(exist_ok=False, parents=True)
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1", CARGO_TARGET_DIR=str(output / "target"))
    if not run(["rustc", "--version"], research, env).startswith("rustc 1.96.0 "):
        raise ValueError("Use the branch's Rust 1.96.0 toolchain.")
    run([sys.executable, "-m", "unittest", "-v", "qualification.hcsn_streaming.backend_tests"],
        research, env, output / "python-tests.log")
    fresh = output / "fresh-fixture.json"
    run([sys.executable, "-m", "qualification.hcsn_streaming.backend_tests", "--fixture", str(fresh)],
        research, env)
    old = research / "codex-rs"
    rc = output / "producer"
    build_workspace(old, rc, ["hepta-neuron"])
    fixture = rc / "hepta-neuron/tests/fixtures/hcsn-streaming-ridge-v1.json"
    shutil.copy(fresh, fixture)
    original = libtest(rc, "codex-hepta-neuron", env, output/"producer-build.log")
    run([original, "hcsn_streaming_update::tests::", "--test-threads=1"], rc, env,
        output / "native-assertions.log")
    # The first run above uses untouched execution and test code. Add an
    # observer to the retained copy of its test to export the native payload.
    test = rc / "hepta-neuron/src/hcsn_streaming_update_tests.rs"
    content = test.read_text()
    line = "    let artifact_digest = Digest32::of_bytes(port.artifact_bytes());"
    if content.count(line) != 1:
        raise ValueError("Pinned emission point changed.")
    test.write_text(content.replace(line, line +
        '\n    let capture = std::env::var("HCSN_TEST_CAPTURE").expect("qualification capture path");'
        '\n    std::fs::write(&capture, port.artifact_bytes()).expect("write the already-produced bytes");'
        '\n    std::fs::write(format!("{capture}.sha256"), artifact_digest.to_string()).expect("write digest");\n'))
    captured = output / "native-candidate.json"
    env["HCSN_TEST_CAPTURE"] = str(captured)
    binary = libtest(rc, "codex-hepta-neuron", env, output/"observer-build.log")
    run([binary, "--exact", "hcsn_streaming_update::tests::actual_ridge_solution_reaches_cell_update_without_live_state_mutation"],
        rc, env, output/"emission.log")
    digest = hashlib.sha256(captured.read_bytes()).hexdigest()
    if digest != Path(str(captured) + ".sha256").read_text().strip():
        raise ValueError("Observer output differs from native digest.")
    mc = output / "consumer"
    build_workspace(mainrepo / "codex-rs", mc, ["hepta-bellman-operator"], probe=True)
    env["CARGO_TARGET_DIR"] = str(output / "consumer-target")
    trace = run(["cargo", "run", "--quiet", "-p", "consumer-probe", "--",
                 str(captured), str(captured)+".sha256"], mc, env, output/"main-decoder.log")
    print(trace.strip())
    # A second fit uses new deterministic support and a presealed held panel.
    # The branch's existing native argument and authority checks are unchanged.
    shadow = output / "shadow"
    shadow_env = {**env, "PYTHONPATH": str(research) + os.pathsep + env.get("PYTHONPATH", "")}
    contract = run([sys.executable, HERE/"shadow.py", "train", shadow, research], research, shadow_env).strip()
    shutil.copy(shadow/"fixture.json", fixture)
    shadow_env["CARGO_TARGET_DIR"] = str(output/"target")
    shadow_env["HCSN_TEST_CAPTURE"] = str(shadow/"native-candidate.json")
    shadow_producer = libtest(rc, "codex-hepta-neuron", shadow_env, output/"shadow-build.log")
    run([shadow_producer, "--exact", "hcsn_streaming_update::tests::actual_ridge_solution_reaches_cell_update_without_live_state_mutation"],
        rc, shadow_env, output/"shadow-emission.log")
    candidate = (shadow/"native-candidate.json.sha256").read_text().strip()
    scoring = run([sys.executable, HERE/"shadow.py", "score", shadow, research, "--contract", contract,
                   "--candidate", candidate, "--payload", shadow/"native-candidate.json"], research, shadow_env)
    (output/"shadow-results.json").write_text(scoring)
    decision = run(["cargo", "run", "--quiet", "-p", "consumer-probe", "--",
                    shadow/"native-candidate.json", shadow/"native-candidate.json.sha256"],
                   mc, env, output/"shadow-main-decoder.log")
    print(decision.strip())
    loaded = libtest(mc, "codex-hepta-bellman-operator", env, output/"main-positive-build.log")
    run([loaded, "loaded::tests::", "--test-threads=1"], mc, env, output/"main-positive.log")


if __name__ == "__main__":
    main()
